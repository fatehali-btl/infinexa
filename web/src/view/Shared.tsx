/** What the assistant would get with the next message of a chat, so that a person can look before sending. */
import { Dialog, DialogBody, DialogContent, DialogSurface, DialogTitle, DialogActions, Button, Text } from '@fluentui/react-components';
import { seg } from '../api';
import { useState } from 'react';
import { Loading, Soft } from '../parts';
import { useData } from '../studio';
import { Remembered } from './Remembered';

interface Known { provider: string; leaves: boolean; project: string; parts: { source: string; name: string; text: string }[]; left_out: string[]; letters: number; memory: boolean }
export function Shared({ chat, text, screen = {}, onClose }: { chat: string; text: string; /** What is open beside the chat now. Without it that of the last message counts. */ screen?: Record<string, string>; onClose: () => void }) {
  const [asked] = useState(text);
  const { data, problem } = useData<Known>(`chats/${seg(chat)}/context?${new URLSearchParams({ ...screen, q: asked.slice(0, 1500) }).toString()}`);
  const sources = [...new Set(data?.parts.map((p) => p.source))];
  return (
    <Dialog open onOpenChange={(_, d) => { if (!d.open) onClose(); }}><DialogSurface><DialogBody>
      <DialogTitle>What the assistant knows here</DialogTitle>
      <DialogContent>
        {problem && <Text>{problem}</Text>}{!data && !problem && <Loading />}
        {data && <>
          <p style={{ marginTop: 0 }}>{data.leaves ? `This is sent to ${data.provider} together with the messages of this chat.` : `${data.provider} answers on this computer. Nothing leaves it.`}</p>
          {data.parts.length === 0 && <Soft>Nothing besides the messages of this chat.</Soft>}
          {sources.map((s) => <section key={s}><Text as="h3" weight="semibold" block style={{ margin: '10px 0 4px' }}>{s}</Text>
            {data.parts.filter((p) => p.source === s).map((p, n) => <div key={n} style={{ overflowWrap: 'anywhere', marginBottom: 6 }}><Text>{p.name}</Text>{p.text.trim().split('\n').map((line, i) => <div key={i}><Soft>{line}</Soft></div>)}</div>)}</section>)}
          {data.left_out.length > 0 && <p><Soft>Not sent, because it does not fit: {data.left_out.join(', ')}</Soft></p>}
          <Remembered scope="chat" place={chat} title="Only for this chat" text="It is forgotten when the chat is deleted." />
          {!data.memory && <p><Soft>Your own memory is switched off in Settings.</Soft></p>}
        </>}
      </DialogContent>
      <DialogActions><Button appearance="primary" onClick={onClose}>Close</Button></DialogActions>
    </DialogBody></DialogSurface></Dialog>
  );
}
