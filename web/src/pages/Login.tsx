import { Button, Card, Field, Input, MessageBar, MessageBarBody, Text } from '@fluentui/react-components';
import { useState } from 'react';
import { post } from '../api';

export function Login({ off }: { off: boolean }) {
  const [name, setName] = useState('');
  const [password, setPassword] = useState('');
  const [problem, setProblem] = useState('');
  const expired = new URLSearchParams(location.search).has('expired');
  return (
    <main style={{ height: '100%', display: 'grid', placeItems: 'center', padding: 16 }}>
      <Card style={{ width: 'min(380px, 100%)', padding: 28, gap: 16 }}>
        <img src="/mark.png" alt="" width={88} height={44} />
        <h1 style={{ margin: 0, fontSize: 20 }}>AutoPilot Studio Next</h1>
        {off ? (
          <><Text>AutoPilot Studio is not running. Start it from the Start menu, then try again.</Text><Button appearance="primary" onClick={() => location.reload()}>Try again</Button></>
        ) : (
          <form style={{ display: 'grid', gap: 14 }} onSubmit={(e) => {
            e.preventDefault();
            post('login', { name, password }).then(() => { location.href = '/'; }, (error: Error) => setProblem(error.message));
          }}>
            <Text>{expired ? 'This link was used already or has expired.' : 'At this computer, open AutoPilot Studio from the Start menu to sign in without a password.'}</Text>
            <Field label="Name"><Input value={name} autoComplete="username" onChange={(_, d) => setName(d.value)} /></Field>
            <Field label="Password"><Input type="password" value={password} autoComplete="current-password" onChange={(_, d) => setPassword(d.value)} /></Field>
            {problem && <MessageBar intent="error"><MessageBarBody>{problem}</MessageBarBody></MessageBar>}
            <Button type="submit" appearance="primary" disabled={!name || !password}>Sign in</Button>
          </form>
        )}
      </Card>
    </main>
  );
}
