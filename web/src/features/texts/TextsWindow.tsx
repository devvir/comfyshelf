// The texts of a part of the app in a window over the page (open.ts opens it).
import { Dialog, DialogBody } from '../../ui';
import { closeTexts, useTextsWindow } from './open';
import { TextsEditor } from './TextsEditor';
import s from './Texts.module.css';

export function TextsWindow() {
  const { of, at } = useTextsWindow();
  return <Dialog opened={of != null} onClose={closeTexts} title="Instructions" size={1080} onTop><DialogBody><div className={s.window}>{of != null && <TextsEditor key={`${of}/${at}`} of={of} at={at} />}</div></DialogBody></Dialog>;
}
