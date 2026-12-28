/** The places of the application, for the navigation and for the settings of the navigation. */
import {
  BriefcaseFilled, BriefcaseRegular,
  AppsFilled, AppsRegular, ChatFilled, ChatRegular, CheckmarkCircleFilled, CheckmarkCircleRegular, DocumentCopyFilled, DocumentCopyRegular, FlashFilled, FlashRegular, HistoryFilled,
  HistoryRegular, HomeFilled, HomeRegular, LaptopFilled, LaptopRegular, PlugConnectedFilled, PlugConnectedRegular, PuzzlePieceFilled, PuzzlePieceRegular,
} from '@fluentui/react-icons';
import type { ComponentType } from 'react';

export interface Place { id: string; name: string; to: string; icon: ComponentType; on: ComponentType; main: boolean }
export const PLACES: Place[] = [
  { id: 'home', name: 'Home', to: '/', icon: HomeRegular, on: HomeFilled, main: true },
  { id: 'chat', name: 'Chat', to: '/chat', icon: ChatRegular, on: ChatFilled, main: true },
  { id: 'apps', name: 'My Apps', to: '/apps', icon: AppsRegular, on: AppsFilled, main: true },
  { id: 'projects', name: 'Projects', to: '/projects', icon: BriefcaseRegular, on: BriefcaseFilled, main: true },
  { id: 'automations', name: 'Automations', to: '/automations', icon: FlashRegular, on: FlashFilled, main: true },
  { id: 'activity', name: 'Activity', to: '/activity', icon: HistoryRegular, on: HistoryFilled, main: true },
  { id: 'approvals', name: 'Approvals', to: '/approvals', icon: CheckmarkCircleRegular, on: CheckmarkCircleFilled, main: true },
  { id: 'templates', name: 'Templates', to: '/templates', icon: DocumentCopyRegular, on: DocumentCopyFilled, main: false },
  { id: 'extensions', name: 'Extensions', to: '/extensions', icon: PuzzlePieceRegular, on: PuzzlePieceFilled, main: false },
  { id: 'connections', name: 'Connections', to: '/connections', icon: PlugConnectedRegular, on: PlugConnectedFilled, main: false },
  { id: 'devices', name: 'Devices', to: '/devices', icon: LaptopRegular, on: LaptopFilled, main: false },
];
/** The places in the order the person chose. New places go to the end, and nothing that waits for a decision can be hidden for good. */
export function ordered(order: string[], hidden: string[]): Place[] {
  const rank = (p: Place) => { const n = order.indexOf(p.id); return n < 0 ? 100 + PLACES.indexOf(p) : n; };
  return [...PLACES].sort((a, b) => rank(a) - rank(b)).filter((p) => !hidden.includes(p.id));
}
