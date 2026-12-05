import { CurrencyPipe, DatePipe, DecimalPipe } from '@angular/common';
import { Component, computed, inject, resource } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Api } from './api';

/** Metric definitions: "Team Overview Page" in the Workflow doc. */
@Component({
  selector: 'app-team-overview',
  imports: [RouterLink, CurrencyPipe, DatePipe, DecimalPipe],
  template: `
    <div class="page-head">
      <h1>Team overview</h1>
      <div class="refresh">
        @if (data.value(); as d) { <small class="muted">As of {{ d.as_of | date: 'd MMM, HH:mm:ss' }}</small> }
        <button class="btn" (click)="data.reload()" [disabled]="data.isLoading()">Refresh</button>
      </div>
    </div>

    @if (data.error()) {
      <p class="error">Could not load the team overview.</p>
    } @else if (data.value(); as d) {
      <div class="tiles">
        <div class="tile"><span>{{ d.open }}</span>Open claims</div>
        <div class="tile" [class.warn]="d.unassigned > 0"><span>{{ d.unassigned }}</span>Unassigned</div>
        <div class="tile"><span>{{ d.awaiting_claimant }}</span>Awaiting claimant</div>
        <div class="tile"><span>{{ d.awaiting_settlement }}</span>Awaiting settlement</div>
      </div>

      <section class="card">
        <h2>Liability exposure</h2>
        <div class="liability">
          <div>
            <small>Estimated (not yet decided)</small>
            <strong>{{ d.estimated_undecided | currency: 'MYR' : 'symbol-narrow' }}</strong>
            @if (d.unassessed_count) {
              <small class="muted">{{ d.unassessed_count }} not yet assessed (amount claimed used)</small>
            }
          </div>
          <span class="op">+</span>
          <div>
            <small>Approved, not yet paid</small>
            <strong>{{ d.approved_unpaid | currency: 'MYR' : 'symbol-narrow' }}</strong>
          </div>
          <span class="op">=</span>
          <div class="total">
            <small>Outstanding exposure</small>
            <strong>{{ d.outstanding_exposure | currency: 'MYR' : 'symbol-narrow' }}</strong>
          </div>
          <div class="paid">
            <small>Paid to date</small>
            <strong>{{ d.paid_to_date | currency: 'MYR' : 'symbol-narrow' }}</strong>
            <small class="muted">not part of exposure</small>
          </div>
        </div>
      </section>

      <section class="card table-wrap">
        <h2>Workload & performance</h2>
        <p class="muted">
          {{ d.resolved }} claims resolved · average
          {{ d.avg_days_to_decision === null ? '—' : (d.avg_days_to_decision | number: '1.1-1') + ' days' }}
          from submission to decision
        </p>
        <table>
          <thead>
            <tr><th>Staff member</th><th>Active</th><th class="bar-col"></th><th>Awaiting claimant</th>
                <th>Resolved</th><th>Avg days to decision</th></tr>
          </thead>
          <tbody>
            @for (w of d.workload; track w.staff.id) {
              <tr>
                <td>{{ w.staff.full_name }}</td>
                <td>{{ w.active }}</td>
                <td class="bar-col"><div class="bar" [style.width.%]="(w.active / maxActive()) * 100"></div></td>
                <td>{{ w.awaiting_claimant }}</td>
                <td>{{ w.resolved }}</td>
                <td>{{ w.avg_days_to_decision === null ? '—' : (w.avg_days_to_decision | number: '1.1-1') }}</td>
              </tr>
            }
          </tbody>
        </table>
      </section>

      <section class="card table-wrap">
        <h2>Oldest open claims</h2>
        <table>
          <thead><tr><th>Reference</th><th>Status</th><th>Assigned to</th><th>Age</th></tr></thead>
          <tbody>
            @for (c of d.oldest_open; track c.id) {
              <tr>
                <td><a [routerLink]="['/claims', c.id]">{{ c.reference }}</a></td>
                <td><span class="badge" [attr.data-status]="c.status">{{ c.status }}</span></td>
                <td>{{ c.assigned_to ?? 'Unassigned' }}</td>
                <td>{{ c.age_days }} {{ c.age_days === 1 ? 'day' : 'days' }}</td>
              </tr>
            } @empty { <tr><td colspan="4" class="muted">No open claims.</td></tr> }
          </tbody>
        </table>
      </section>
    } @else {
      <p class="muted">Loading…</p>
    }
  `,
})
export class TeamOverviewPage {
  private api = inject(Api);
  protected data = resource({ loader: () => this.api.team() });
  protected maxActive = computed(() => Math.max(1, ...(this.data.value()?.workload.map((w) => w.active) ?? [])));
}
