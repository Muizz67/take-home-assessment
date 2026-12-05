import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { Api, INCIDENT_TYPES, errorMessage } from './api';

@Component({
  selector: 'app-submit-claim',
  imports: [FormsModule, RouterLink],
  template: `
    <div class="page-head"><h1>Report an incident</h1></div>
    <form class="card form" #f="ngForm" (ngSubmit)="submit()">
      <div class="grid-2">
        <label>Incident type
          <select name="type" [(ngModel)]="form.incident_type" required>
            @for (t of types; track t) { <option [value]="t">{{ t }}</option> }
          </select>
        </label>
        <label>Incident date
          <input type="date" name="date" [(ngModel)]="form.incident_date" [max]="today" required />
        </label>
      </div>
      <label>Location
        <input name="location" [(ngModel)]="form.incident_location" required minlength="2" maxlength="255"
               placeholder="Street, city" />
      </label>
      <label>What happened?
        <textarea name="description" rows="5" [(ngModel)]="form.description" required minlength="10" maxlength="5000"
                  placeholder="Describe the incident and any damage or loss (at least 10 characters)"></textarea>
      </label>
      <div class="grid-2">
        <label>Amount claimed (RM) <small>optional</small>
          <input type="number" name="amount" min="0.01" step="0.01" [(ngModel)]="form.claimed_amount" />
        </label>
        <label>Policy number <small>optional</small>
          <input name="policy" [(ngModel)]="form.policy_number" maxlength="50" />
        </label>
      </div>
      <label>Supporting documents <small>optional · PDF, JPEG, PNG or TXT, max 10 MB each</small>
        <input type="file" multiple accept=".pdf,.jpg,.jpeg,.png,.txt" (change)="files = $any($event.target).files" />
      </label>

      @if (error()) { <p class="error" role="alert">{{ error() }}</p> }
      <div class="actions">
        <a class="btn" routerLink="/claims">Cancel</a>
        <button class="btn primary" type="submit" [disabled]="f.invalid || busy()">
          {{ busy() ? 'Submitting…' : 'Submit claim' }}
        </button>
      </div>
    </form>
  `,
})
export class SubmitClaimPage {
  private api = inject(Api);
  private router = inject(Router);
  protected types = INCIDENT_TYPES;
  protected today = new Date().toISOString().slice(0, 10);
  protected form = {
    incident_type: 'Motor', incident_date: '', incident_location: '', description: '',
    claimed_amount: null as number | null, policy_number: '',
  };
  protected files: FileList | null = null;
  protected busy = signal(false);
  protected error = signal('');

  async submit() {
    this.busy.set(true);
    this.error.set('');
    try {
      const claim = await this.api.submit({ ...this.form, claimed_amount: this.form.claimed_amount || null });
      // The claim exists even if an upload fails; the detail page shows what arrived.
      const failed: string[] = [];
      for (const file of Array.from(this.files ?? [])) {
        await this.api.upload(claim.id, file).catch(() => failed.push(file.name));
      }
      await this.router.navigate(['/claims', claim.id], {
        state: failed.length ? { notice: `Claim submitted, but these files failed to upload: ${failed.join(', ')}` } : {},
      });
    } catch (err) {
      this.error.set(errorMessage(err));
    } finally {
      this.busy.set(false);
    }
  }
}
