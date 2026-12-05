import { Component, inject, resource } from '@angular/core';
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { Api } from './api';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  template: `
    <header>
      <a routerLink="/claims" class="brand">Claims<span>MS</span></a>
      @if (api.user(); as u) {
        <nav>
          @if (u.role === 'claimant') {
            <a routerLink="/claims" routerLinkActive="active" [routerLinkActiveOptions]="{ exact: true }">My claims</a>
            <a routerLink="/claims/new" routerLinkActive="active">Report an incident</a>
          } @else {
            <a routerLink="/claims" routerLinkActive="active" [routerLinkActiveOptions]="{ exact: true }">Claims queue</a>
            <a routerLink="/team" routerLinkActive="active">Team overview</a>
          }
        </nav>
      }
      <label class="switcher">
        <span>Acting as <small>(demo)</small></span>
        <!-- [selected] per option, not [value] on the select: the options load after the user does -->
        <select (change)="switchTo($any($event.target).value)">
          <option value="" disabled [selected]="!api.user()">Choose an account…</option>
          @for (group of ['claimant', 'staff']; track group) {
            <optgroup [label]="group === 'staff' ? 'Claims staff' : 'Claimants'">
              @for (u of users.value() ?? []; track u.id) {
                @if (u.role === group) { <option [value]="u.id" [selected]="u.id === api.user()?.id">{{ u.full_name }}</option> }
              }
            </optgroup>
          }
        </select>
      </label>
    </header>

    <main>
      @if (api.user(); as u) {
        <!-- keyed on the user so every page reloads its data after switching account -->
        @for (id of [u.id]; track id) { <router-outlet /> }
      } @else {
        <section class="card welcome">
          <h1>Claims Management System</h1>
          <p>This is a prototype. Pick a demo account in the top-right to act as a claimant or as claims staff.</p>
          @if (users.error()) { <p class="error">Cannot reach the backend. Start it on port 8000.</p> }
        </section>
      }
    </main>
  `,
})
export class App {
  protected api = inject(Api);
  private router = inject(Router);
  protected users = resource({ loader: () => this.api.users() });

  async switchTo(id: string) {
    await this.api.switchTo(id);
    await this.router.navigateByUrl('/claims');
  }
}
