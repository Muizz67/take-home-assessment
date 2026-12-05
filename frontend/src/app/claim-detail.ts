import { CurrencyPipe, DatePipe } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { Component, computed, inject, input, resource, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { Api, errorMessage } from './api';

const CLOSED = ['Settled', 'Rejected'];

/** One page for both roles. The API already strips internal fields for claimants. */
@Component({
  selector: 'app-claim-detail',
  imports: [FormsModule, RouterLink, DatePipe, CurrencyPipe],
  template: `
    <a class="back" routerLink="/claims">← Back to {{ isStaff ? 'queue' : 'my claims' }}</a>

    @if (claim.error()) {
      <p class="card error">This claim does not exist or you do not have access to it.</p>
    } @else if (claim.value(); as c) {
      <div class="page-head">
        <h1>{{ c.reference }}</h1>
        <span class="badge lg" [attr.data-status]="c.status">{{ c.status }}</span>
      </div>

      @if (notice()) { <p class="notice" role="status">{{ notice() }}</p> }
      @if (error()) { <p class="error" role="alert">{{ error() }}</p> }

      <div class="detail-grid">
        <div class="stack">
          <!-- ===== Actions ===== -->
          @if (isStaff && open()) {
            <section class="card actions-card">
              <h2>Actions</h2>
              @if (!c.assigned_to) {
                <p>Nobody is handling this claim.</p>
                <button class="btn primary" [disabled]="busy()" (click)="run('pickup')">Pick up claim</button>
              } @else if (!mine()) {
                <p>Assigned to <strong>{{ c.assigned_to.full_name }}</strong>. You can take it over if they are unavailable.</p>
                <form (ngSubmit)="run('takeover', { reason: f.reason })" class="inline-form">
                  <input name="reason" [(ngModel)]="f.reason" placeholder="Reason, e.g. Dana is on leave" required minlength="3" />
                  <button class="btn" [disabled]="busy() || f.reason.trim().length < 3">Take over</button>
                </form>
              } @else {
                @if (c.status === 'Under Review' || c.status === 'Assessment') {
                  <details>
                    <summary>Request more information</summary>
                    <form (ngSubmit)="run('information-requests', { message: f.message })">
                      <textarea name="message" rows="3" [(ngModel)]="f.message" placeholder="What does the claimant need to provide?"></textarea>
                      <button class="btn" [disabled]="busy() || f.message.trim().length < 5">Send request</button>
                    </form>
                  </details>
                }
                @if (c.status === 'Under Review') {
                  <details open>
                    <summary>Record assessment</summary>
                    <form (ngSubmit)="run('assessment', { estimated_liability: f.estimate, notes: f.notes || null })">
                      <label>Estimated liability (RM)
                        <input type="number" name="estimate" min="0.01" step="0.01" [(ngModel)]="f.estimate" />
                      </label>
                      <label>Internal notes <small>not shown to the claimant</small>
                        <textarea name="notes" rows="2" [(ngModel)]="f.notes"></textarea>
                      </label>
                      <button class="btn primary" [disabled]="busy() || !(f.estimate > 0)">Save assessment</button>
                    </form>
                  </details>
                }
                @if (c.status === 'Assessment') {
                  <details open>
                    <summary>Approve</summary>
                    <form (ngSubmit)="decide('approve')">
                      <label>Approved amount (RM)
                        <input type="number" name="amount" min="0.01" step="0.01" [(ngModel)]="f.amount" />
                      </label>
                      <button class="btn primary" [disabled]="busy() || !(f.amount > 0)">Approve claim</button>
                    </form>
                  </details>
                }
                @if (c.status === 'Under Review' || c.status === 'Assessment') {
                  <details>
                    <summary>Reject</summary>
                    <form (ngSubmit)="decide('reject')">
                      <label>Reason <small>shown to the claimant</small>
                        <textarea name="rejectReason" rows="2" [(ngModel)]="f.rejectReason"></textarea>
                      </label>
                      <button class="btn danger" [disabled]="busy() || !f.rejectReason.trim()">Reject claim</button>
                    </form>
                  </details>
                }
                @if (c.status === 'Information Required') {
                  <p class="muted">Waiting for the claimant to respond.</p>
                }
                @if (c.status === 'Approved') {
                  <form (ngSubmit)="settle()">
                    <label>Payment reference for {{ c.approved_amount | currency: 'MYR' : 'symbol-narrow' }}
                      <input name="paymentRef" [(ngModel)]="f.paymentRef" placeholder="e.g. PAY-20261206-01" />
                    </label>
                    <button class="btn primary" [disabled]="busy() || f.paymentRef.trim().length < 3">Mark as settled</button>
                  </form>
                }
                <button class="btn link" [disabled]="busy()" (click)="run('release')">Release back to queue</button>
              }
            </section>
          }

          @if (!isStaff && openRequest(); as r) {
            <section class="card actions-card attention">
              <h2>We need more information</h2>
              <blockquote>{{ r.message }}</blockquote>
              <form (ngSubmit)="respond(r.id)">
                <textarea name="response" rows="4" [(ngModel)]="f.response" placeholder="Your answer"></textarea>
                <label>Attach files <small>optional · PDF, JPEG, PNG or TXT, max 10 MB each</small>
                  <input type="file" multiple accept=".pdf,.jpg,.jpeg,.png,.txt" (change)="files = $any($event.target).files" />
                </label>
                <button class="btn primary" [disabled]="busy() || f.response.trim().length < 2">Send response</button>
              </form>
            </section>
          }

          <!-- ===== Outcome ===== -->
          @if (c.status === 'Approved' || c.status === 'Settled') {
            <section class="card outcome ok">
              <h2>{{ c.status === 'Settled' ? 'Settled' : 'Approved — payment in progress' }}</h2>
              <p>Approved amount: <strong>{{ c.approved_amount | currency: 'MYR' : 'symbol-narrow' }}</strong>
                 on {{ c.decided_at | date: 'd MMM y' }}</p>
              @if (c.settled_at) {
                <p>Paid {{ c.settled_amount | currency: 'MYR' : 'symbol-narrow' }} on {{ c.settled_at | date: 'd MMM y' }}
                   (ref {{ c.payment_reference }})</p>
              }
            </section>
          }
          @if (c.status === 'Rejected') {
            <section class="card outcome bad">
              <h2>Claim rejected</h2>
              <p>{{ c.rejection_reason }}</p>
              <p class="muted">Decided on {{ c.decided_at | date: 'd MMM y' }}</p>
            </section>
          }

          <!-- ===== Claim ===== -->
          <section class="card">
            <h2>Incident</h2>
            <dl>
              <dt>Type</dt><dd>{{ c.incident_type }}</dd>
              <dt>Date</dt><dd>{{ c.incident_date | date: 'd MMM y' }}</dd>
              <dt>Location</dt><dd>{{ c.incident_location }}</dd>
              <dt>Amount claimed</dt>
              <dd>{{ c.claimed_amount === null ? 'Not stated' : (c.claimed_amount | currency: 'MYR' : 'symbol-narrow') }}</dd>
              <dt>Policy number</dt><dd>{{ c.policy_number ?? '—' }}</dd>
              @if (isStaff) {
                <dt>Claimant</dt><dd>{{ c.claimant.full_name }}</dd>
                <dt>Assigned to</dt><dd>{{ c.assigned_to?.full_name ?? 'Unassigned' }}</dd>
              }
              <dt>Submitted</dt><dd>{{ c.submitted_at | date: 'd MMM y, HH:mm' }}</dd>
            </dl>
            <h3>Description</h3>
            <p class="prewrap">{{ c.description }}</p>
          </section>

          @if (isStaff && c.estimated_liability !== null) {
            <section class="card internal">
              <h2>Assessment <small class="tag">internal</small></h2>
              <p>Estimated liability: <strong>{{ c.estimated_liability | currency: 'MYR' : 'symbol-narrow' }}</strong></p>
              @if (c.assessment_notes) { <p class="prewrap">{{ c.assessment_notes }}</p> }
            </section>
          }

          @if (c.information_requests.length) {
            <section class="card">
              <h2>Information requests</h2>
              @for (r of c.information_requests; track r.id) {
                <div class="qa">
                  <p><strong>{{ r.requested_by.full_name }}</strong> asked on {{ r.created_at | date: 'd MMM' }}:</p>
                  <blockquote>{{ r.message }}</blockquote>
                  @if (r.response) {
                    <p><strong>Response</strong> on {{ r.responded_at | date: 'd MMM' }}:</p>
                    <blockquote class="answer">{{ r.response }}</blockquote>
                  } @else { <p class="muted">No response yet.</p> }
                </div>
              }
            </section>
          }

          <section class="card">
            <h2>Documents</h2>
            @for (d of c.documents; track d.id) {
              <p class="doc">
                <a [href]="'/api/claims/' + c.id + '/documents/' + d.id" target="_blank" rel="noopener">{{ d.original_filename }}</a>
                <small class="muted">{{ d.size_bytes < 1024 ? d.size_bytes + ' B' : (d.size_bytes / 1024).toFixed(0) + ' KB' }} · {{ d.uploaded_by.full_name }} · {{ d.created_at | date: 'd MMM' }}</small>
              </p>
            } @empty { <p class="muted">No documents.</p> }
            @if (canUpload() && !openRequest()) {
              <label class="upload">Add a document
                <input type="file" accept=".pdf,.jpg,.jpeg,.png,.txt" [disabled]="busy()" (change)="uploadOne($event)" />
              </label>
            }
          </section>
        </div>

        <!-- ===== Timeline ===== -->
        <section class="card timeline">
          <h2>History</h2>
          <ol>
            @for (h of c.history.slice().reverse(); track h.id) {
              <li [class.internal]="h.internal">
                <div class="when">{{ h.created_at | date: 'd MMM y, HH:mm' }}</div>
                <div><strong>{{ h.action }}</strong>
                  @if (h.internal) { <small class="tag">internal</small> }
                </div>
                @if (h.to_status) { <div class="muted">Status → {{ h.to_status }}</div> }
                @if (h.note) { <div class="prewrap note">{{ h.note }}</div> }
                <div class="muted small">by {{ h.actor.full_name }}</div>
              </li>
            }
          </ol>
        </section>
      </div>
    } @else {
      <p class="muted">Loading…</p>
    }
  `,
})
export class ClaimDetailPage {
  private api = inject(Api);
  readonly id = input.required<string>();

  protected isStaff = this.api.user()?.role === 'staff';
  protected claim = resource({ params: () => this.id(), loader: ({ params }) => this.api.claim(params) });
  protected busy = signal(false);
  protected error = signal('');
  protected notice = signal<string>(history.state?.notice ?? '');
  protected f = this.blankForm();
  protected files: FileList | null = null;

  protected open = computed(() => !CLOSED.includes(this.claim.value()?.status ?? ''));
  protected mine = computed(() => this.claim.value()?.assigned_to?.id === this.api.user()?.id);
  protected openRequest = computed(() =>
    this.claim.value()?.status === 'Information Required'
      ? this.claim.value()?.information_requests.find((r) => !r.responded_at)
      : undefined,
  );
  protected canUpload = computed(() => this.open() && (!this.isStaff || this.mine()));

  private blankForm() {
    return { reason: '', message: '', response: '', notes: '', rejectReason: '', paymentRef: '',
      estimate: null as unknown as number, amount: null as unknown as number };
  }

  /** Runs a workflow action. On a 409 (someone else changed the claim) reload so the page is current. */
  protected async run(action: string, body: object = {}) {
    const current = this.claim.value();
    if (!current) return;
    this.busy.set(true);
    this.error.set('');
    this.notice.set('');
    try {
      this.claim.set(await this.api.act(current, action, body));
      this.f = this.blankForm();
    } catch (err) {
      this.error.set(errorMessage(err));
      if (err instanceof HttpErrorResponse && err.status === 409) this.claim.reload();
    } finally {
      this.busy.set(false);
    }
  }

  protected decide(outcome: 'approve' | 'reject') {
    const c = this.claim.value()!;
    const question = outcome === 'approve'
      ? `Approve ${c.reference} for RM ${Number(this.f.amount).toFixed(2)}?`
      : `Reject ${c.reference}? The claimant will see your reason.`;
    if (!confirm(question)) return;
    return this.run('decision', outcome === 'approve'
      ? { outcome, approved_amount: this.f.amount }
      : { outcome, reason: this.f.rejectReason });
  }

  protected settle() {
    const c = this.claim.value()!;
    if (!confirm(`Mark ${c.reference} as paid (RM ${c.approved_amount?.toFixed(2)})?`)) return;
    return this.run('settlement', { payment_reference: this.f.paymentRef });
  }

  protected respond(requestId: string) {
    const files = Array.from(this.files ?? []);
    this.files = null;
    // Upload first, while the claim is still waiting on the claimant; then send the answer.
    return this.uploadAll(files).then((failed) =>
      this.run(`information-requests/${requestId}/response`, { response: this.f.response }).then(() => {
        if (failed.length) this.error.set(`Response sent, but these files failed to upload: ${failed.join(', ')}`);
      }),
    );
  }

  protected async uploadOne(event: Event) {
    const input = event.target as HTMLInputElement;
    const failed = await this.uploadAll(Array.from(input.files ?? []));
    input.value = '';
    if (!failed.length) this.claim.reload();
  }

  private async uploadAll(files: File[]): Promise<string[]> {
    const failed: string[] = [];
    this.busy.set(true);
    for (const file of files) {
      try {
        await this.api.upload(this.id(), file);
      } catch (err) {
        failed.push(file.name);
        this.error.set(`${file.name}: ${errorMessage(err)}`);
      }
    }
    this.busy.set(false);
    return failed;
  }
}
