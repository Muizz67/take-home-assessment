import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';

export type Role = 'claimant' | 'staff';
export type ClaimStatus =
  | 'Submitted' | 'Under Review' | 'Information Required' | 'Assessment' | 'Approved' | 'Settled' | 'Rejected';

export interface User { id: string; email: string; full_name: string; role: Role; }
export interface UserBrief { id: string; full_name: string; }

export interface ClaimSummary {
  id: string; reference: string; status: ClaimStatus; incident_type: string; incident_date: string;
  claimed_amount: number | null; submitted_at: string; updated_at: string;
  claimant: UserBrief; assigned_to: UserBrief | null;
}

export interface ClaimDetail extends ClaimSummary {
  incident_location: string; description: string; policy_number: string | null;
  approved_amount: number | null; rejection_reason: string | null; decided_at: string | null;
  payment_reference: string | null; settled_amount: number | null; settled_at: string | null;
  estimated_liability: number | null; assessment_notes: string | null; decided_by: UserBrief | null;
  history: { id: string; action: string; from_status: string | null; to_status: string | null;
    note: string | null; internal: boolean; created_at: string; actor: UserBrief }[];
  information_requests: { id: string; message: string; response: string | null; created_at: string;
    responded_at: string | null; requested_by: UserBrief }[];
  documents: { id: string; original_filename: string; size_bytes: number; created_at: string; uploaded_by: UserBrief }[];
}

export interface TeamOverview {
  as_of: string; open: number; unassigned: number; with_staff: number; awaiting_claimant: number;
  awaiting_settlement: number; resolved: number; avg_days_to_decision: number | null;
  estimated_undecided: number; unassessed_count: number; approved_unpaid: number;
  outstanding_exposure: number; paid_to_date: number;
  workload: { staff: UserBrief; active: number; awaiting_claimant: number; resolved: number;
    avg_days_to_decision: number | null }[];
  oldest_open: { id: string; reference: string; status: ClaimStatus; assigned_to: string | null; age_days: number }[];
}

export const INCIDENT_TYPES = ['Motor', 'Property', 'Travel', 'Health', 'Liability', 'Other'];

/** Turns an API error into the sentence the backend wrote (FastAPI `detail`). */
export function errorMessage(err: unknown): string {
  if (!(err instanceof HttpErrorResponse)) return 'Something went wrong.';
  const detail = err.error?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.map((d) => String(d.msg).replace(/^Value error, /, '')).join('. ');
  return err.status === 0 ? 'Cannot reach the server. Is the backend running?' : `Request failed (${err.status}).`;
}

@Injectable({ providedIn: 'root' })
export class Api {
  private http = inject(HttpClient);
  readonly user = signal<User | null>(null);

  async loadMe() {
    this.user.set(await firstValueFrom(this.http.get<User>('/api/auth/me')).catch(() => null));
  }

  users() { return firstValueFrom(this.http.get<User[]>('/api/auth/users')); }

  async switchTo(userId: string) {
    this.user.set(await firstValueFrom(this.http.post<User>('/api/auth/switch', { user_id: userId })));
  }

  claims(view = 'all') { return firstValueFrom(this.http.get<ClaimSummary[]>('/api/claims', { params: { view } })); }
  claim(id: string) { return firstValueFrom(this.http.get<ClaimDetail>(`/api/claims/${id}`)); }
  submit(body: object) { return firstValueFrom(this.http.post<ClaimDetail>('/api/claims', body)); }
  team() { return firstValueFrom(this.http.get<TeamOverview>('/api/dashboard/team')); }

  /** Every workflow action: POST /api/claims/{id}/{action} with the status the user saw. */
  act(claim: ClaimDetail, action: string, body: object = {}) {
    return firstValueFrom(
      this.http.post<ClaimDetail>(`/api/claims/${claim.id}/${action}`, { expected_status: claim.status, ...body }),
    );
  }

  upload(claimId: string, file: File) {
    const form = new FormData();
    form.append('file', file);
    return firstValueFrom(this.http.post(`/api/claims/${claimId}/documents`, form));
  }
}
