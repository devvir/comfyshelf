// A link on the canvas, as ComfyUI draws it: a curve with a dot in its middle; the dot opens the link's menu.
// The dot is drawn with the curve (the same SVG). As a label of React Flow's (EdgeLabelRenderer) every link kept
// its own watch on the canvas's state, and a workflow of hundreds of links took most of a minute to open.
import { memo } from 'react';
import { BaseEdge, getBezierPath, type EdgeProps } from '@xyflow/react';
import { showMenu } from '../../ui';
import { linkMenu } from './menus';
import { canvas } from './store';
import s from './Canvas.module.css';

export const LinkEdge = memo(function LinkEdge(p: EdgeProps) {
  const [path, x, y] = getBezierPath(p);
  const open = (e: { clientX: number; clientY: number }) => showMenu(e.clientX, e.clientY, linkMenu(+p.id, x, y, from => canvas().set({ search: { x, y, from } })));
  return <>
    <BaseEdge id={p.id} path={path} style={p.style} interactionWidth={12} />
    <circle className={`nodrag nopan ${s.linkDot}`} role="button" tabIndex={0} aria-label="Link menu" cx={x} cy={y} r={4.5}
      style={{ fill: String(p.style?.stroke ?? '#9aa3b0'), opacity: p.style?.opacity }}
      onClick={open} onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { const b = e.currentTarget.getBoundingClientRect(); open({ clientX: b.x + b.width / 2, clientY: b.y + b.height / 2 }); } }} />
  </>;
});
