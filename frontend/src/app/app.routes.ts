import { inject } from '@angular/core';
import { CanActivateFn, Router, Routes } from '@angular/router';
import { Api, Role } from './api';
import { ClaimDetailPage } from './claim-detail';
import { ClaimListPage } from './claim-list';
import { SubmitClaimPage } from './submit-claim';
import { TeamOverviewPage } from './team-overview';

/** Navigation only. The backend enforces every permission on its own. */
const role = (r: Role): CanActivateFn => () =>
  inject(Api).user()?.role === r || inject(Router).createUrlTree(['/claims']);

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'claims' },
  { path: 'claims', component: ClaimListPage },
  { path: 'claims/new', component: SubmitClaimPage, canActivate: [role('claimant')] },
  { path: 'claims/:id', component: ClaimDetailPage },
  { path: 'team', component: TeamOverviewPage, canActivate: [role('staff')] },
  { path: '**', redirectTo: 'claims' },
];
