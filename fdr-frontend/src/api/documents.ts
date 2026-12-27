import { apiClient } from './client';
import type { DocumentIntegrityResponse, DocumentRecord, ExtractionResponse } from '../types';

export const documentsApi = {
  upload: async (fdrId: string, file: File, documentType = 'FDR_RECEIPT'): Promise<DocumentRecord> => {
    const formData = new FormData();
    formData.append('file', file);
    return apiClient.upload<DocumentRecord>(`/fdrs/${fdrId}/documents?document_type=${encodeURIComponent(documentType)}`, formData);
  },

  listByFDR: async (fdrId: string): Promise<DocumentRecord[]> => {
    return apiClient.get<DocumentRecord[]>(`/fdrs/${fdrId}/documents`);
  },

  downloadDocument: async (fdrId: string, documentId: string): Promise<Blob> => {
    return apiClient.downloadBlob(`/fdrs/${fdrId}/documents/${documentId}/download`);
  },

  getExtraction: async (fdrId: string, documentId: string): Promise<ExtractionResponse> => {
    return apiClient.get<ExtractionResponse>(`/fdrs/${fdrId}/documents/${documentId}/extractions`);
  },

  reprocessExtraction: async (fdrId: string, documentId: string): Promise<ExtractionResponse> => {
    return apiClient.post<ExtractionResponse>(`/fdrs/${fdrId}/documents/${documentId}/extract`);
  },

  downloadExtractionPdf: async (fdrId: string, documentId: string): Promise<Blob> => {
    return apiClient.downloadBlob(`/fdrs/${fdrId}/documents/${documentId}/extraction-pdf`);
  },

  verifyIntegrity: async (documentId: string, fdrId?: string): Promise<DocumentIntegrityResponse> => {
    if (fdrId) {
      return apiClient.post<DocumentIntegrityResponse>(`/fdrs/${fdrId}/documents/${documentId}/verify-integrity`);
    }
    return apiClient.post<DocumentIntegrityResponse>(`/documents/${documentId}/verify-integrity`);
  },
};
