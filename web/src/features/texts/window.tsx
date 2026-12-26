import type { WindowDef } from '../../app/windows';
import { Dialog, DialogBody } from '../../ui';
import { closeTexts, useTextsWindow } from './open';
import { TextsEditor } from './TextsEditor';
import s from './Texts.module.css';

function View() {
  const { of, at } = useTextsWindow();
  return <Dialog opened={of != null} onClose={closeTexts} title="Instructions" size={1080} onTop><DialogBody><div className={s.window}>{of != null && <TextsEditor key={`${of}/${at}`} of={of} at={at} />}</div></DialogBody></Dialog>;
}
export const window: WindowDef = { name: 'Instructions', View, order: 90, close: closeTexts };
