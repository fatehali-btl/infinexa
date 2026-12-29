/** Making backups, keeping some on this computer, and putting one back. */
import { Button, Divider, Field, Input, makeStyles, MessageBar, MessageBarBody, Spinner, Switch, Text, tokens, Tooltip } from '@fluentui/react-components';
import { ArchiveRegular, ArrowDownloadRegular, ArrowUploadRegular, DeleteRegular, LockClosedRegular, SaveRegular } from '@fluentui/react-icons';
import { type ReactElement, useRef, useState } from 'react';
import { download, get, post, remove } from '../api';
import { PRODUCT } from '../brand';
import { Section } from '../layout';
import { ago, Ask, Soft } from '../parts';
import { useData, useStudio } from '../studio';
import { stamp } from '../times';

interface Holds { made: number; version: string; holds: Record<string, number>; size: number; sealed: boolean }
interface Kept extends Holds { name: string }
interface Look extends Holds { left_out: string[] }
interface State { empty: boolean; waiting: Look | null; agreed: boolean; problem: string; locked: { size: number } | null; no_password: string; kept: Kept[] }
const HELD: [string, string, string][] = [['apps', 'app', 'apps'], ['projects', 'project', 'projects'], ['chats', 'chat', 'chats'], ['runs', 'run', 'runs'], ['records', 'record', 'records'], ['memories', 'remembered thing', 'remembered things'], ['extensions', 'extension', 'extensions'], ['people', 'other person', 'other people']];
const held = (x: Holds) => HELD.filter(([k]) => x.holds[k]).map(([k, one, many]) => `${x.holds[k]} ${x.holds[k] === 1 ? one : many}`).join(', ') || 'only settings';
const size = (n: number) => (n < 1024 * 1024 ? `${Math.max(1, Math.round(n / 1024)).toLocaleString()} KB` : `${(n / 1024 / 1024).toFixed(n < 100 * 1024 * 1024 ? 1 : 0)} MB`);
const SHORTEST = 10;

const useStyles = makeStyles({
  row: { display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' },
  words: { display: 'flex', gap: '12px', flexWrap: 'wrap', alignItems: 'flex-start', '& > *': { flex: '1 1 220px', maxWidth: '360px' } },
  line: { display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap', padding: '8px 0', ':not(:first-child)': { borderTop: `1px solid ${tokens.colorNeutralStroke2}` } },
  about: { flex: '1 1 220px', minWidth: 0, display: 'flex', flexDirection: 'column', overflowWrap: 'anywhere' },
  list: { listStyle: 'none', margin: 0, padding: 0 },
});

/** A backup holds everything of everybody, so only the owner of this computer sees this. */
export function Backup() {
  const s = useStyles();
  const { me, act, off } = useStudio();
  const mine = me.user === 'owner';
  const { data, again } = useData<State>(mine ? 'backup' : null);
  const [busy, setBusy] = useState('');
  const [closed, setClosed] = useState(false);
  const [word, setWord] = useState('');
  const [same, setSame] = useState('');
  const [opens, setOpens] = useState('');
  const [wrong, setWrong] = useState('');
  const [drop, setDrop] = useState<Kept | null>(null);
  const picker = useRef<HTMLInputElement>(null);
  if (!mine) return null;
  const work = async (what: string, job: () => Promise<unknown>, done?: string) => { setBusy(what); const ok = await act(job, done); setBusy(''); again(); return ok; };
  const icon = (what: string, other: ReactElement) => (busy === what ? <Spinner size="tiny" /> : other);
  const ready = !closed || (word.length >= SHORTEST && word === same);
  const make = async (what: string, job: (body: object) => Promise<unknown>, done: string) => { if (await work(what, () => job(closed ? { password: word } : {}), done)) { setWord(''); setSame(''); } };
  /** What is wrong stands beside the password, and is gone with the next try. A file that turned out to be damaged is not there any more, so that is said above all. */
  const open = async () => {
    setBusy('open');
    let why = '';
    try { await post('backup/open', { password: opens }); setOpens(''); } catch (e) { why = e instanceof Error ? e.message : String(e); }
    const now = why ? await get<State>('backup').catch(() => null) : null;
    if (why && now && !now.locked) await act(() => Promise.reject(new Error(why)));
    setWrong(why);
    setBusy('');
    again();
  };
  const found = data?.waiting;
  return <Section title="Backup" icon={ArchiveRegular} text="One file with your apps, chats, projects, records, extensions and history. Stored keys and sign-in passwords are not in it. What you typed into chats, records or memory is.">
    <Switch checked={closed} disabled={!data || !!data.no_password} label="Protect it with a password" onChange={(_, d) => { setClosed(d.checked); setWord(''); setSame(''); }} />
    {data?.no_password && <Soft>{data.no_password}</Soft>}
    {closed ? <><div className={s.words}>
      <Field label="Password of the backup" hint={`At least ${SHORTEST} characters`}><Input type="password" autoComplete="new-password" value={word} onChange={(_, d) => setWord(d.value)} /></Field>
      <Field label="The same password again" validationState={same && same !== word ? 'error' : 'none'} validationMessage={same && same !== word ? 'The two are not the same.' : undefined}><Input type="password" autoComplete="new-password" value={same} onChange={(_, d) => setSame(d.value)} /></Field></div>
      <MessageBar intent="warning" layout="multiline"><MessageBarBody>Keep the password in a safe place. Without it nobody can open the backup, and it cannot be reset.</MessageBarBody></MessageBar></>
      : <MessageBar intent="warning" layout="multiline"><MessageBarBody>Without a password the file is not encrypted. Keep it where only you can read it.</MessageBarBody></MessageBar>}
    <div className={s.row}>
      <Button disabled={!!busy || !ready} icon={icon('make', <ArrowDownloadRegular />)} onClick={() => void make('make', (body) => download('backup', body), 'The backup is in your downloads.')}>{busy === 'make' ? 'Making the backup' : 'Make a backup'}</Button>
      <Button disabled={!!busy || !ready} icon={icon('keep', <SaveRegular />)} onClick={() => void make('keep', (body) => post('backup/kept', body), 'The backup was made and checked.')}>{busy === 'keep' ? 'Making and checking it' : 'Keep one on this computer'}</Button></div>
    {!!data?.kept.length && <><Text weight="semibold">Kept on this computer</Text>
      <Soft>They are no protection if this computer is lost: download one and keep it elsewhere. How many are kept is decided under Privacy.</Soft>
      <ul className={s.list} aria-label="Kept backups">{data.kept.map((k) => <li key={k.name} className={s.line}>{k.sealed ? <LockClosedRegular aria-label="With a password" /> : <ArchiveRegular aria-label="Without a password" />}
        <div className={s.about}><Text>{stamp(k.made)}, {ago(k.made)}</Text><Soft>{k.sealed ? 'With a password' : 'No password'}, {size(k.size)}, {held(k)}</Soft></div>
        <Button size="small" as="a" href={`/api/backup/kept/${encodeURIComponent(k.name)}`} download={k.name} icon={<ArrowDownloadRegular />} aria-label={`Download the backup of ${stamp(k.made)}`}>Download</Button>
        <Tooltip content={`Delete the backup of ${stamp(k.made)}`} relationship="label"><Button size="small" appearance="subtle" icon={<DeleteRegular />} disabled={!!busy} onClick={() => setDrop(k)} /></Tooltip></li>)}</ul></>}
    <Divider /><Text weight="semibold">Put a backup back</Text>
    {data?.problem && <MessageBar intent="error" layout="multiline"><MessageBarBody>The backup was not put back. {data.problem}</MessageBarBody></MessageBar>}
    {data && !data.empty ? <Soft>This works only where nothing was made yet, so that nothing is overwritten. There is data here already.</Soft> : <>
      <Soft>Afterwards everything is switched off. Each app needs your approval again, and keys, addresses of services and passwords of other people have to be entered again.</Soft>
      <input ref={picker} type="file" hidden accept=".zip,.sealed,application/zip" aria-label="Backup file" onChange={(e) => { const file = e.target.files?.[0]; e.target.value = ''; setOpens(''); setWrong(''); if (file) void work('read', () => post('backup/file', file)); }} />
      {data?.locked && <form onSubmit={(e) => { e.preventDefault(); void open(); }}>
        <Field label="Password of this backup" validationState={wrong ? 'error' : 'none'} validationMessage={wrong || undefined} hint={`The file is ${size(data.locked.size)} and protected with a password.`}>{(field) => <div className={s.row}>
          <Input {...field} type="password" autoComplete="off" value={opens} onChange={(_, d) => { setOpens(d.value); setWrong(''); }} />
          <Button type="submit" appearance="primary" disabled={!!busy || !opens} icon={busy === 'open' ? <Spinner size="tiny" /> : undefined}>{busy === 'open' ? 'Opening it' : 'Open'}</Button>
          <Button disabled={!!busy} onClick={() => { setOpens(''); setWrong(''); void work('drop', () => remove('backup/file')); }}>Cancel</Button></div>}</Field></form>}
      <div><Button disabled={!data || !!busy} icon={icon('read', <ArrowUploadRegular />)} onClick={() => picker.current?.click()}>{busy === 'read' ? 'Checking the file' : data?.locked ? 'Choose another backup' : 'Choose a backup'}</Button></div></>}
    <Ask open={!!found && !data?.problem && !busy} title="Put this backup back?" text={found ? `Made ${stamp(found.made)} with version ${found.version}, ${size(found.size)}${found.sealed ? ', with a password' : ''}. It holds ${held(found)}. ${PRODUCT} closes now and puts it back when you start it again.` : ''} yes="Put it back and end"
      onNo={() => void act(() => remove('backup/file')).then(again)} onYes={() => { setBusy('end'); void act(() => post('backup/restore')).then((ok) => { if (ok) off(); else { setBusy(''); again(); } }); }}>
      {!!found?.left_out.length && <><Text weight="semibold">What to know</Text><ul style={{ margin: '4px 0 0', paddingLeft: 20 }}>{found.left_out.map((x) => <li key={x}>{x}</li>)}</ul></>}</Ask>
    <Ask open={!!drop} danger title="Delete this backup?" text={drop ? `The backup of ${stamp(drop.made)} is deleted from this computer. This cannot be undone.` : ''} yes="Delete" onNo={() => setDrop(null)}
      onYes={() => { const name = drop?.name ?? ''; setDrop(null); void work('delete', () => remove(`backup/kept/${encodeURIComponent(name)}`), 'Deleted.'); }} /></Section>;
}
