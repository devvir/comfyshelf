// A window's body in two columns: what it acts on (an image, a prompt) on the left, the form on the right;
// one column on a narrow screen. aside: the left column's width ('96px', or a share like '1fr').
import s from './DialogLayout.module.css';

export function DialogLayout({ aside, asideWidth = '96px', mainWidth = '1fr', children }: {
  aside: React.ReactNode; asideWidth?: string; mainWidth?: string; children: React.ReactNode }) {
  return <div className={s.body} style={{ gridTemplateColumns: `minmax(0, ${asideWidth}) minmax(0, ${mainWidth})` }}>
    <div className={s.aside}>{aside}</div><div className={s.main}>{children}</div>
  </div>;
}
