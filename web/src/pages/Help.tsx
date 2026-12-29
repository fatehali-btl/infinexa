import { Button, Text } from '@fluentui/react-components';
import { PRODUCT } from '../brand';
import { AppsRegular, ArrowRepeatAllRegular, CalendarClockRegular, CheckmarkCircleRegular, EditRegular, KeyboardRegular, PuzzlePieceRegular, ShieldRegular } from '@fluentui/react-icons';
import type { ComponentType } from 'react';
import { Columns, Page, Section } from '../layout';
import { useStudio } from '../studio';

const TOPICS: [string, string, ComponentType][] = [
  ['How do I make an app?', 'Describe in the chat what should happen by itself, and when. The assistant builds the steps and an interface for it. Fill in what is missing, choose Save as App, then approve it.', AppsRegular],
  ['Why do I have to approve?', 'Before an app may run, you see each step with its settings and what it can reach. When you change the steps, their settings or the time, the new version asks again. Changing only the interface does not.', CheckmarkCircleRegular],
  ['How do I change an app?', 'Open it and choose Change with the assistant, for example: Show failed repositories at the top. You see what changes before you apply it. In the technical view you can also change it by hand. Every version stays and can be restored.', EditRegular],
  ['When do schedules run?', 'Schedules run in a background process on this computer, also when this page is closed. The computer must be on. Under Devices you can let the background process start with Windows. A missed run can happen once afterwards.', CalendarClockRegular],
  ['What happens after a failure?', 'The run shows which step failed and why. Try again what did not work repeats only those steps. In an app with a step in n8n, trying again repeats every step. When it is not known whether a step had an effect, for example after a power cut, it is never repeated by itself.', ArrowRepeatAllRegular],
  ['What if the assistant cannot do something?', 'It says so and looks for a fitting extension. An extension for a REST service can be made from its OpenAPI description. The project documentation explains how.', PuzzlePieceRegular],
  ['Who sees my data?', 'Your apps, chats and results stay on this computer. Keys are in the vault of the system. A chat with an online assistant sends your messages to that provider.', ShieldRegular],
];
export default function Help() {
  const { go } = useStudio();
  return (
    <Page title="Help" text={`How ${PRODUCT} works, in short.`} actions={<Button icon={<KeyboardRegular />} onClick={() => go('/settings?group=Shortcuts')}>Keyboard shortcuts</Button>}>
      <Columns>{TOPICS.map(([q, a, icon]) => <Section key={q} title={q} icon={icon}><Text>{a}</Text></Section>)}</Columns>
    </Page>
  );
}
