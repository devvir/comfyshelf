// Words to copy with a click each (a LoRA's trigger words).
import { copy } from '../notify';
import s from './CopyWords.module.css';

export function CopyWords({ words, what }: { words: string[]; what: string }) {
  return <span className={s.words}>{words.map(x => <button key={x} type="button" className={s.word} title="Copy" onClick={() => copy(x, what)}>{x}</button>)}</span>;
}
