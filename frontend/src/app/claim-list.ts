import { CurrencyPipe, DatePipe } from '@angular/common';
import { Component, inject, resource, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Api } from './api';

const STAFF_VIEWS = [
  { key: 'unassigned', label: 'Unassigned' },
  { key: 'mine', label: 'My claims' },
  { key: 'awaiting_claimant', label: 'Awaiting claimant' },
  { key: 'assessment', label: 'In assessment' },
  { key: 'all', label: 'All claims' },
];

/** Claimant: "My claims". Staff: the claims queue with tabs. */
@Component({
  selector: 'app-claim-list',
  imports: [RouterLink, DatePipe, CurrencyPipe],
  template: `
    <div class="page-head">
      <h1>{{ isStaff ? 'Claims queue' : 'My claims' }}</h1>
      @if (!isStaff) { <a class="btn primary" routerLink="/claims/new">Report an incident</a> }
    </div>

    @if (isStaff) {
      <div class="tabs" role="tablist">
        @for (v of views; track v.key) {
          <button role="tab" [attr.aria-selected]="view() === v.key" [class.active]="view() === v.key"
                  (click)="view.set(v.key)">{{ v.label }}</button>
        }
      </div>
    }

    @if (claims.error()) {
      <p class="error">Could not load claims.</p>
    } @else if (claims.value(); as list) {
      @if (list.length === 0) {
        <p class="card empty">
          {{ isStaff ? 'Nothing here right now.' : 'You have not reported any incidents yet.' }}
        </p>
      } @else {
        <div class="card table-wrap">
          <table>
            <thead>
              <tr>
                <th>Reference</th><th>Type</th><th>Submitted</th><th>Amount claimed</th>
                @if (isStaff) { <th>Claimant</th><th>Assigned to</th> }
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              @for (c of list; track c.id) {
                <tr>
                  <td><a [routerLink]="['/claims', c.id]">{{ c.reference }}</a></td>
                  <td>{{ c.incident_type }}</td>
                  <td>{{ c.submitted_at | date: 'd MMM y' }}</td>
                  <td>{{ c.claimed_amount === null ? '—' : (c.claimed_amount | currency: 'MYR' : 'symbol-narrow') }}</td>
                  @if (isStaff) {
                    <td>{{ c.claimant.full_name }}</td>
                    <td>{{ c.assigned_to?.full_name ?? '—' }}</td>
                  }
                  <td><span class="badge" [attr.data-status]="c.status">{{ c.status }}</span></td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      }
    } @else {
      <p class="muted">Loading…</p>
    }
  `,
})
export class ClaimListPage {
  private api = inject(Api);
  protected isStaff = this.api.user()?.role === 'staff';
  protected views = STAFF_VIEWS;
  protected view = signal(this.isStaff ? 'unassigned' : 'all');
  protected claims = resource({ params: () => this.view(), loader: ({ params }) => this.api.claims(params) });
}
