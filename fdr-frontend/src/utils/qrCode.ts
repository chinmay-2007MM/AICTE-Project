/**
 * Standalone ISO/IEC 18004 Compliant QR Code Generator
 * Pure TypeScript implementation with zero external dependencies.
 */

const GF256_EXP = new Uint8Array(512);
const GF256_LOG = new Uint8Array(256);
(() => {
  let x = 1;
  for (let i = 0; i < 255; i++) {
    GF256_EXP[i] = x;
    GF256_LOG[x] = i;
    x <<= 1;
    if (x & 256) x ^= 0x11d;
  }
  for (let i = 255; i < 512; i++) {
    GF256_EXP[i] = GF256_EXP[i - 255];
  }
})();

function gfMul(x: number, y: number): number {
  if (x === 0 || y === 0) return 0;
  return GF256_EXP[GF256_LOG[x] + GF256_LOG[y]];
}

function reedSolomonComputeDivisor(degree: number): Uint8Array {
  let result = new Uint8Array(degree + 1);
  result[0] = 1;
  let root = 1;
  for (let i = 0; i < degree; i++) {
    const next = new Uint8Array(degree + 1);
    for (let j = 0; j <= degree; j++) {
      next[j] = gfMul(result[j], root);
      if (j > 0) next[j] ^= result[j - 1];
    }
    result = next;
    root = (root << 1) ^ (root & 128 ? 0x11d : 0);
  }
  return result;
}

function reedSolomonComputeRemainder(data: Uint8Array, divisor: Uint8Array): Uint8Array {
  const deg = divisor.length - 1;
  const result = new Uint8Array(deg);
  for (const b of data) {
    const factor = b ^ result[0];
    for (let i = 0; i < deg - 1; i++) {
      result[i] = result[i + 1] ^ gfMul(divisor[i + 1], factor);
    }
    result[deg - 1] = gfMul(divisor[deg], factor);
  }
  return result;
}

export class QrMatrix {
  public readonly version: number;
  public readonly errorCorrectionLevel: number;
  public readonly size: number;
  public readonly modules: boolean[][];
  private readonly isFunction: boolean[][];

  constructor(version: number, errorCorrectionLevel: number, dataCodewords: Uint8Array, msk: number = -1) {
    this.version = version;
    this.errorCorrectionLevel = errorCorrectionLevel;
    this.size = version * 4 + 17;

    this.modules = Array.from({ length: this.size }, () => Array(this.size).fill(false));
    this.isFunction = Array.from({ length: this.size }, () => Array(this.size).fill(false));

    this.drawFunctionPatterns();
    const allCodewords = this.addEccAndInterleave(dataCodewords);
    this.drawCodewords(allCodewords);

    if (msk < 0) {
      let minPenalty = Infinity;
      let bestMask = 0;
      for (let i = 0; i < 8; i++) {
        this.applyMask(i);
        this.drawFormatBits(i);
        const penalty = this.getPenaltyScore();
        if (penalty < minPenalty) {
          minPenalty = penalty;
          bestMask = i;
        }
        this.applyMask(i); // undo
      }
      msk = bestMask;
    }

    this.applyMask(msk);
    this.drawFormatBits(msk);
  }

  private setFunctionModule(x: number, y: number, isDark: boolean): void {
    this.modules[y][x] = isDark;
    this.isFunction[y][x] = true;
  }

  private drawFunctionPatterns(): void {
    const size = this.size;
    for (let i = 0; i < size; i++) {
      this.setFunctionModule(6, i, i % 2 === 0);
      this.setFunctionModule(i, 6, i % 2 === 0);
    }
    this.drawFinderPattern(0, 0);
    this.drawFinderPattern(size - 7, 0);
    this.drawFinderPattern(0, size - 7);

    const alignPos = QrMatrix.getAlignmentPatternPositions(this.version);
    for (let i = 0; i < alignPos.length; i++) {
      for (let j = 0; j < alignPos.length; j++) {
        if (
          (i === 0 && j === 0) ||
          (i === 0 && j === alignPos.length - 1) ||
          (i === alignPos.length - 1 && j === 0)
        ) {
          continue;
        }
        this.drawAlignmentPattern(alignPos[i], alignPos[j]);
      }
    }

    this.drawFormatBits(0);
    this.setFunctionModule(8, size - 8, true);
  }

  private drawFinderPattern(x: number, y: number): void {
    for (let dy = -1; dy <= 7; dy++) {
      for (let dx = -1; dx <= 7; dx++) {
        const nx = x + dx;
        const ny = y + dy;
        if (nx >= 0 && nx < this.size && ny >= 0 && ny < this.size) {
          const dist = Math.max(Math.abs(dx - 3), Math.abs(dy - 3));
          const isDark = dist !== 2 && dx >= 0 && dx <= 6 && dy >= 0 && dy <= 6;
          this.setFunctionModule(nx, ny, isDark);
        }
      }
    }
  }

  private drawAlignmentPattern(x: number, y: number): void {
    for (let dy = -2; dy <= 2; dy++) {
      for (let dx = -2; dx <= 2; dx++) {
        this.setFunctionModule(x + dx, y + dy, Math.max(Math.abs(dx), Math.abs(dy)) !== 1);
      }
    }
  }

  private drawFormatBits(mask: number): void {
    const formatData = (this.errorCorrectionLevel << 3) | mask;
    let rem = formatData;
    for (let i = 0; i < 10; i++) {
      rem = (rem << 1) ^ ((rem >>> 9) * 0x537);
    }
    const bits = ((formatData << 10) | rem) ^ 0x5412;
    const size = this.size;

    for (let i = 0; i <= 5; i++) this.setFunctionModule(8, i, ((bits >>> i) & 1) !== 0);
    this.setFunctionModule(8, 7, ((bits >>> 6) & 1) !== 0);
    this.setFunctionModule(8, 8, ((bits >>> 7) & 1) !== 0);
    this.setFunctionModule(7, 8, ((bits >>> 8) & 1) !== 0);
    for (let i = 9; i < 15; i++) this.setFunctionModule(14 - i, 8, ((bits >>> i) & 1) !== 0);

    for (let i = 0; i < 8; i++) this.setFunctionModule(size - 1 - i, 8, ((bits >>> i) & 1) !== 0);
    for (let i = 8; i < 15; i++) this.setFunctionModule(8, size - 15 + i, ((bits >>> i) & 1) !== 0);
  }

  private drawCodewords(data: Uint8Array): void {
    let i = 0;
    for (let right = this.size - 1; right >= 1; right -= 2) {
      if (right === 6) right = 5;
      for (let vert = 0; vert < this.size; vert++) {
        for (let j = 0; j < 2; j++) {
          const x = right - j;
          const upward = ((right + 1) & 2) === 0;
          const y = upward ? this.size - 1 - vert : vert;
          if (!this.isFunction[y][x] && i < data.length * 8) {
            this.modules[y][x] = ((data[i >>> 3] >>> (7 - (i & 7))) & 1) !== 0;
            i++;
          }
        }
      }
    }
  }

  private applyMask(mask: number): void {
    for (let y = 0; y < this.size; y++) {
      for (let x = 0; x < this.size; x++) {
        if (!this.isFunction[y][x]) {
          let invert = false;
          switch (mask) {
            case 0: invert = (x + y) % 2 === 0; break;
            case 1: invert = y % 2 === 0; break;
            case 2: invert = x % 3 === 0; break;
            case 3: invert = (x + y) % 3 === 0; break;
            case 4: invert = (Math.floor(x / 3) + Math.floor(y / 2)) % 2 === 0; break;
            case 5: invert = ((x * y) % 2) + ((x * y) % 3) === 0; break;
            case 6: invert = (((x * y) % 2) + ((x * y) % 3)) % 2 === 0; break;
            case 7: invert = (((x + y) % 2) + ((x * y) % 3)) % 2 === 0; break;
          }
          if (invert) this.modules[y][x] = !this.modules[y][x];
        }
      }
    }
  }

  private getPenaltyScore(): number {
    let penalty = 0;
    const size = this.size;
    for (let y = 0; y < size; y++) {
      let colorX = false;
      let countX = 0;
      let colorY = false;
      let countY = 0;
      for (let x = 0; x < size; x++) {
        if (x === 0 || this.modules[y][x] !== colorX) {
          colorX = this.modules[y][x];
          countX = 1;
        } else {
          countX++;
          if (countX === 5) penalty += 3;
          else if (countX > 5) penalty++;
        }
        if (x === 0 || this.modules[x][y] !== colorY) {
          colorY = this.modules[x][y];
          countY = 1;
        } else {
          countY++;
          if (countY === 5) penalty += 3;
          else if (countY > 5) penalty++;
        }
      }
    }
    return penalty;
  }

  private addEccAndInterleave(data: Uint8Array): Uint8Array {
    const ver = this.version;
    const ecl = this.errorCorrectionLevel;
    const numBlocks = QrMatrix.NUM_ERROR_CORRECTION_BLOCKS[ecl][ver];
    const blockEccLen = QrMatrix.ECC_CODEWORDS_PER_BLOCK[ecl][ver];
    const rawCodewords = QrMatrix.getNumRawDataModules(ver) / 8;
    const numShortBlocks = numBlocks - (rawCodewords % numBlocks);
    const shortBlockLen = Math.floor(rawCodewords / numBlocks);

    const blocks: { data: Uint8Array; ecc: Uint8Array }[] = [];
    const rsDivisor = reedSolomonComputeDivisor(blockEccLen);
    let k = 0;
    for (let i = 0; i < numBlocks; i++) {
      const datLen = shortBlockLen - blockEccLen + (i >= numShortBlocks ? 1 : 0);
      const dat = data.slice(k, k + datLen);
      k += datLen;
      const ecc = reedSolomonComputeRemainder(dat, rsDivisor);
      blocks.push({ data: dat, ecc });
    }

    const result = new Uint8Array(rawCodewords);
    let p = 0;
    const maxDatLen = Math.max(...blocks.map((b) => b.data.length));
    for (let i = 0; i < maxDatLen; i++) {
      for (const b of blocks) {
        if (i < b.data.length) result[p++] = b.data[i];
      }
    }
    for (let i = 0; i < blockEccLen; i++) {
      for (const b of blocks) {
        result[p++] = b.ecc[i];
      }
    }
    return result;
  }

  private static getAlignmentPatternPositions(ver: number): number[] {
    if (ver === 1) return [];
    const num = Math.floor(ver / 7) + 2;
    const step = Math.ceil((ver * 4 + 4) / (num * 2 - 2)) * 2;
    const result = [6];
    for (let pos = ver * 4 + 10; result.length < num; pos -= step) {
      result.splice(1, 0, pos);
    }
    return result;
  }

  private static getNumRawDataModules(ver: number): number {
    let result = (16 * ver + 128) * ver + 64;
    if (ver >= 2) {
      const numAlign = Math.floor(ver / 7) + 2;
      result -= (25 * numAlign - 10) * numAlign - 55;
      if (ver >= 7) result -= 36;
    }
    return result;
  }

  public static encodeText(text: string, ecl: number = 1): QrMatrix {
    const bytes = new TextEncoder().encode(text);
    let ver = 1;
    let dataCapacity = 0;
    for (; ver <= 10; ver++) {
      const totalCodewords = QrMatrix.getNumRawDataModules(ver) / 8;
      const eccCodewords =
        QrMatrix.ECC_CODEWORDS_PER_BLOCK[ecl][ver] * QrMatrix.NUM_ERROR_CORRECTION_BLOCKS[ecl][ver];
      dataCapacity = totalCodewords - eccCodewords;
      const headerBits = 4 + 8;
      if (bytes.length * 8 + headerBits <= dataCapacity * 8) {
        break;
      }
    }
    if (ver > 10) throw new Error("Data string exceeds supported QR capacity");

    const bb: number[] = [];
    const appendBits = (val: number, len: number) => {
      for (let i = len - 1; i >= 0; i--) {
        bb.push((val >>> i) & 1);
      }
    };

    appendBits(4, 4);
    appendBits(bytes.length, 8);
    for (const b of bytes) appendBits(b, 8);

    const padLen = Math.min(4, dataCapacity * 8 - bb.length);
    appendBits(0, padLen);
    while (bb.length % 8 !== 0) bb.push(0);

    const padBytes = [0xec, 0x11];
    let padIdx = 0;
    while (bb.length < dataCapacity * 8) {
      appendBits(padBytes[padIdx % 2], 8);
      padIdx++;
    }

    const dataCodewords = new Uint8Array(dataCapacity);
    for (let i = 0; i < dataCapacity; i++) {
      let b = 0;
      for (let j = 0; j < 8; j++) {
        b = (b << 1) | bb[i * 8 + j];
      }
      dataCodewords[i] = b;
    }

    return new QrMatrix(ver, ecl, dataCodewords);
  }

  private static ECC_CODEWORDS_PER_BLOCK: number[][] = [
    [],
    [0, 7, 10, 15, 20, 26, 18, 20, 24, 30, 18],
    [0, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26],
    [0, 13, 22, 18, 26, 18, 24, 18, 22, 20, 24],
    [0, 17, 28, 22, 16, 22, 28, 26, 26, 24, 28],
  ];

  private static NUM_ERROR_CORRECTION_BLOCKS: number[][] = [
    [],
    [0, 1, 1, 1, 1, 1, 2, 2, 2, 2, 4],
    [0, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5],
    [0, 1, 1, 2, 2, 4, 4, 6, 6, 8, 8],
    [0, 1, 1, 2, 4, 4, 4, 5, 6, 8, 8],
  ];
}

/**
 * Converts a QR boolean matrix to an SVG path string.
 */
export function qrToSvgPath(modules: boolean[][]): { path: string; size: number } {
  const size = modules.length;
  let path = "";
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      if (modules[y][x]) {
        path += `M${x},${y}h1v1h-1z `;
      }
    }
  }
  return { path, size };
}

