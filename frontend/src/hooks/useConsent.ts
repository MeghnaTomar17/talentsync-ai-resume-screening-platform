import { useQuery } from '@tanstack/react-query';
import { listConsents } from '@/services/resumeService';
import type { ConsentPurpose } from '@/types/api';

export function useConsent(purpose: ConsentPurpose) {
  const query = useQuery({ queryKey: ['consents'], queryFn: listConsents });
  const state = query.data?.find((consent) => consent.purpose === purpose);
  return { state, isLoading: query.isLoading, isError: query.isError };
}
