/** The files of one record. The server decides who may see, add and delete them, and which files it takes. */
import { Button, Dialog, DialogActions, DialogBody, DialogContent, DialogSurface, DialogTitle, makeStyles, MessageBar, MessageBarBody, tokens, Tooltip } from '@fluentui/react-components';
import { ArrowDownloadRegular, ArrowUploadRegular, DeleteRegular } from '@fluentui/react-icons';
import { useRef, useState } from 'react';
import { call, post } from '../api';
import { ago, Ask, fileSize, Loading, Soft } from '../parts';
import { useData } from '../studio';

// The same as in domain/files.py, which checks every file again.
const LARGEST = 10_000_000;
const KINDS = '.pdf,.png,.jpg,.jpeg,.gif,.webp,.docx,.xlsx,.pptx,.odt,.ods,.odp,.txt,.csv,.md';

interface Found { files: { id: string; name: string; size: number; at: number; by: string }[]; revision: number; change: boolean }

const useStyles = makeStyles({
  list: { listStyle: 'none', margin: 0, padding: 0 },
  line: { display: 'flex', gap: '8px', alignItems: 'center', padding: '8px 0', ':not(:first-child)': { borderTop: `1px solid ${tokens.colorNeutralStroke2}` } },
  about: { flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', overflowWrap: 'anywhere' },
});

/** It stays in the page when it is closed, so that the keyboard can go back to where it was. */
export function RecordFiles({ open, app, entity, record, title, archived, onChanged, onClose }: {
  open: boolean; app: string; entity: string; record: string; title: string; archived: boolean; onChanged: () => void; onClose: () => void;
}) {
  const s = useStyles();
  const base = `apps/${encodeURIComponent(app)}/data/${encodeURIComponent(entity)}/${encodeURIComponent(record)}/files`;
  const { data, problem: unread, again } = useData<Found>(base);
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);
  const [gone, setGone] = useState<Found['files'][number] | null>(null);
  const picker = useRef<HTMLInputElement>(null);
  const adding = useRef<HTMLButtonElement>(null);
  const change = !archived && data?.change === true;
  const work = async (what: () => Promise<unknown>) => {
    setBusy(true); setProblem('');
    try { await what(); } catch (e) { setProblem(e instanceof Error ? e.message : 'This did not work.'); }
    again(); onChanged(); setBusy(false);
  };
  const add = (file: File) => {
    if (file.size > LARGEST) { setProblem(`This file is larger than ${LARGEST / 1_000_000} MB.`); return; }
    void work(() => call('POST', `${base}?revision=${data?.revision ?? 0}`, file, { 'X-File-Name': encodeURIComponent(file.name) }));
  };
  return (
    <Dialog open={open} onOpenChange={(_, d) => { if (!d.open) onClose(); }}>
      <DialogSurface>
        <DialogBody>
          <DialogTitle>Files of <bdi>{title}</bdi></DialogTitle>
          <DialogContent>
            {(problem || unread) && <MessageBar intent="error" layout="multiline"><MessageBarBody>{problem || unread}</MessageBarBody></MessageBar>}
            {!data ? !unread && <Loading /> : data.files.length === 0 ? <Soft>No files yet.</Soft> : (
              <ul className={s.list}>
                {data.files.map((f) => (
                  <li key={f.id} className={s.line}>
                    <span className={s.about}><bdi>{f.name}</bdi><Soft>{fileSize(f.size)}, {f.by}, {ago(f.at)}</Soft></span>
                    <Tooltip content={`Download ${f.name}`} relationship="label"><Button as="a" appearance="subtle" icon={<ArrowDownloadRegular />} href={`/api/apps/${encodeURIComponent(app)}/files/${encodeURIComponent(f.id)}`} download /></Tooltip>
                    {change && <Tooltip content={`Delete ${f.name}`} relationship="label"><Button appearance="subtle" icon={<DeleteRegular />} disabledFocusable={busy} onClick={() => setGone(f)} /></Tooltip>}
                  </li>
                ))}
              </ul>
            )}
            {change && <Soft>Documents, pictures and text files, at most {LARGEST / 1_000_000} MB each and 10 for each record.</Soft>}
          </DialogContent>
          <DialogActions>
            {change && <><input ref={picker} type="file" hidden accept={KINDS} onChange={(e) => { const f = e.target.files?.[0]; if (f) add(f); e.target.value = ''; }} />
              <Button ref={adding} appearance="primary" icon={<ArrowUploadRegular />} disabledFocusable={busy} onClick={() => picker.current?.click()}>{busy ? 'Working' : 'Add file'}</Button></>}
            <Button onClick={onClose}>Close</Button>
          </DialogActions>
        </DialogBody>
        <Ask open={!!gone} danger title="Delete this file?" text={gone?.name} yes="Delete" onNo={() => setGone(null)}
          onYes={() => { const f = gone; setGone(null); if (f) void work(() => post(`${base}/${encodeURIComponent(f.id)}/remove`, { revision: data?.revision ?? 0 })).then(() => adding.current?.focus()); }} />
      </DialogSurface>
    </Dialog>
  );
}
