import { Button, MessageBar, MessageBarActions, MessageBarBody } from '@fluentui/react-components';
import { post, seg } from '../api';
import { useStudio } from '../studio';

/** The program ended before the answer came. */
export function Unanswered({ chat, again }: { chat: string; again: () => void }) {
  const { act, may } = useStudio();
  return <MessageBar intent="warning" layout="multiline"><MessageBarBody>The program ended before this was answered. Nothing was lost.</MessageBarBody>{may('edit') && <MessageBarActions><Button size="small" onClick={() => void act(() => post(`chats/${seg(chat)}/again`)).then(again)}>Answer it now</Button></MessageBarActions>}</MessageBar>;
}
