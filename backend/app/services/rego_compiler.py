import json
import re
from typing import Any, Dict, List, Optional


class RegoCompilationError(Exception):
    """Raised when structured rules cannot be translated to valid Rego."""
    pass


class RegoCompiler:
    """
    Translates structured, typed condition rules into secure Rego v1 modules.
    Guarantees no arbitrary code execution: sanitizes field paths and formats values.
    """

    ALLOWED_OPERATORS = {
        "EQUALS": "==",
        "NOT_EQUALS": "!=",
        "GREATER_THAN": ">",
        "GREATER_THAN_OR_EQUAL": ">=",
        "LESS_THAN": "<",
        "LESS_THAN_OR_EQUAL": "<=",
        "IN": "in",
        "NOT_IN": "not in",
        "CONTAINS": "contains",
    }

    FIELD_REGEX = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_.]*$")

    @classmethod
    def sanitize_field(cls, field: str) -> str:
        """Ensures field is a safe dot-separated attribute path."""
        field = field.strip()
        if field.startswith("input."):
            field = field[6:]
        if not cls.FIELD_REGEX.match(field):
            raise RegoCompilationError(f"Invalid field name identifier: '{field}'")
        return f"input.{field}"

    @classmethod
    def format_value(cls, value: Any, operator: str) -> str:
        """Safely formats and JSON-escapes literal values for Rego."""
        if operator in ("IN", "NOT_IN"):
            if isinstance(value, str):
                # Attempt to parse comma-delimited strings or JSON lists
                try:
                    val_parsed = json.loads(value)
                    if isinstance(val_parsed, list):
                        return json.dumps(val_parsed)
                except Exception:
                    pass
                items = [x.strip() for x in value.split(",") if x.strip()]
                return json.dumps(items)
            elif isinstance(value, (list, set, tuple)):
                return json.dumps(list(value))
            raise RegoCompilationError(f"Operator {operator} requires a list value.")

        if operator in ("GREATER_THAN", "GREATER_THAN_OR_EQUAL", "LESS_THAN", "LESS_THAN_OR_EQUAL"):
            try:
                num = float(value)
                if num.is_integer():
                    return str(int(num))
                return str(num)
            except (ValueError, TypeError):
                raise RegoCompilationError(f"Operator {operator} requires a numeric value, got '{value}'")

        if isinstance(value, bool):
            return "true" if value else "false"

        if value is None:
            return "null"

        return json.dumps(value)

    @classmethod
    def compile_condition(cls, condition: Dict[str, Any]) -> str:
        """Compiles a single condition item into a Rego predicate."""
        field_raw = condition.get("field", "")
        op_raw = condition.get("operator", "EQUALS").upper().strip()
        val_raw = condition.get("value")

        if op_raw not in cls.ALLOWED_OPERATORS:
            raise RegoCompilationError(f"Unsupported operator '{op_raw}'")

        safe_field = cls.sanitize_field(field_raw)
        safe_val = cls.format_value(val_raw, op_raw)

        if op_raw == "EQUALS":
            return f"{safe_field} == {safe_val}"
        elif op_raw == "NOT_EQUALS":
            return f"{safe_field} != {safe_val}"
        elif op_raw == "GREATER_THAN":
            return f"{safe_field} > {safe_val}"
        elif op_raw == "GREATER_THAN_OR_EQUAL":
            return f"{safe_field} >= {safe_val}"
        elif op_raw == "LESS_THAN":
            return f"{safe_field} < {safe_val}"
        elif op_raw == "LESS_THAN_OR_EQUAL":
            return f"{safe_field} <= {safe_val}"
        elif op_raw == "IN":
            return f"{safe_field} in {safe_val}"
        elif op_raw == "NOT_IN":
            return f"not ({safe_field} in {safe_val})"
        elif op_raw == "CONTAINS":
            if isinstance(val_raw, str):
                return f"contains(lower(string({safe_field})), lower({safe_val}))"
            return f"{safe_val} in {safe_field}"

        raise RegoCompilationError(f"Cannot generate code for operator {op_raw}")

    @classmethod
    def compile_to_rego(
        cls,
        category: str,
        code: str,
        rules_definition: Dict[str, Any],
    ) -> str:
        """
        Compiles the full policy definition into a validated Rego v1 document.
        """
        cat_slug = re.sub(r"[^a-zA-Z0-9_]", "_", category.lower())
        code_slug = re.sub(r"[^a-zA-Z0-9_]", "_", code.lower())
        pkg_name = f"fdrpravah.policies.{cat_slug}.{code_slug}"

        default_decision = rules_definition.get("default_decision", "ALLOW").upper()
        default_allow = "true" if default_decision == "ALLOW" else "false"

        rules = rules_definition.get("rules", [])
        if not isinstance(rules, list):
            raise RegoCompilationError("Field 'rules' must be a list of rule definitions.")

        deny_blocks = []
        review_blocks = []
        allow_blocks = []
        matched_blocks = []

        for idx, rule in enumerate(rules, start=1):
            rule_id = rule.get("rule_id", f"R{idx}")
            action = rule.get("action", "DENY").upper().strip()
            reason_code = rule.get("reason_code", f"RULE_{idx}_MATCHED").strip()
            msg = rule.get("message", f"Rule {rule_id} triggered").strip()
            full_reason_str = json.dumps(f"{reason_code}: {msg}")
            safe_rule_id = json.dumps(rule_id)

            conditions = rule.get("conditions", [])
            logical_op = rule.get("logical_operator", "AND").upper().strip()

            if not conditions:
                continue

            compiled_conds = [cls.compile_condition(c) for c in conditions]

            if logical_op == "OR":
                # In Rego, OR logic across conditions is represented by multiple clauses
                for c_expr in compiled_conds:
                    block = (
                        f"    {c_expr}\n"
                        f"    msg := {full_reason_str}"
                    )
                    match_block = (
                        f"    {c_expr}\n"
                        f"    rid := {safe_rule_id}"
                    )
                    if action == "DENY":
                        deny_blocks.append(block)
                    elif action == "REQUIRE_REVIEW":
                        review_blocks.append(block)
                    elif action == "ALLOW":
                        allow_blocks.append(block)
                    matched_blocks.append(match_block)
            else:
                # AND logic: all conditions in the same clause
                body = "\n".join(f"    {c}" for c in compiled_conds)
                block = (
                    f"{body}\n"
                    f"    msg := {full_reason_str}"
                )
                match_block = (
                    f"{body}\n"
                    f"    rid := {safe_rule_id}"
                )
                if action == "DENY":
                    deny_blocks.append(block)
                elif action == "REQUIRE_REVIEW":
                    review_blocks.append(block)
                elif action == "ALLOW":
                    allow_blocks.append(block)
                matched_blocks.append(match_block)

        # Assemble Rego module
        lines = [
            f"# Auto-generated policy module for AICTE FDRPravah",
            f"# Policy Code: {code}",
            f"# Category: {category}",
            f"package {pkg_name}",
            "",
            "import rego.v1",
            "",
            f"default allow := {default_allow}",
            f"default decision := \"{default_decision.lower()}\"",
            "",
        ]

        if deny_blocks:
            for b in deny_blocks:
                lines.append(f"deny_reasons contains msg if {{\n{b}\n}}\n")
        else:
            lines.append("deny_reasons := set()\n")

        if review_blocks:
            for b in review_blocks:
                lines.append(f"review_reasons contains msg if {{\n{b}\n}}\n")
        else:
            lines.append("review_reasons := set()\n")

        if matched_blocks:
            for mb in matched_blocks:
                lines.append(f"matched_rules contains rid if {{\n{mb}\n}}\n")
        else:
            lines.append("matched_rules := set()\n")

        # Decision resolution logic
        lines.extend([
            "decision := \"deny\" if {",
            "    count(deny_reasons) > 0",
            "} else := \"require_review\" if {",
            "    count(review_reasons) > 0",
            f"}} else := \"{default_decision.lower()}\"",
            "",
            "allow := (decision == \"allow\")",
            "reason_codes := deny_reasons | review_reasons",
            "",
            "details := {",
            f'    "policy_code": "{code}",',
            f'    "category": "{category}",',
            '    "deny_count": count(deny_reasons),',
            '    "review_count": count(review_reasons),',
            "}",
            "",
        ])

        return "\n".join(lines)


rego_compiler = RegoCompiler()


def compile_rules_to_rego(
    category_or_pkg: str,
    rules_definition: Dict[str, Any],
    code: Optional[str] = None,
) -> str:
    """Convenience helper to compile structured rules into Rego v1."""
    if code is None:
        parts = category_or_pkg.split(".")
        if len(parts) >= 2:
            cat = parts[-2]
            cd = parts[-1]
        else:
            cat = "general"
            cd = category_or_pkg
        return RegoCompiler.compile_to_rego(cat, cd, rules_definition)
    return RegoCompiler.compile_to_rego(category_or_pkg, code, rules_definition)
