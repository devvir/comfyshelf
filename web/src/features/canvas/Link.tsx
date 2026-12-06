// A link on the canvas, as ComfyUI draws it: a curve with a dot in its middle; the dot opens the link's menu.
import { memo } from 'react';
import { BaseEdge, EdgeLabelRenderer, getBezierPath, type EdgeProps } from '@xyflow/react';
import { showMenu } from '../../ui';
import { linkMenu } from './menus';
import { canvas } from './store';
import s from './Canvas.module.css';

export const LinkEdge = memo(function LinkEdge(p: EdgeProps) {
  const [path, x, y] = getBezierPath(p);
  return <>
    <BaseEdge id={p.id} path={path} style={p.style} interactionWidth={12} />
    <EdgeLabelRenderer>
      <button type="button" className={`nodrag nopan ${s.linkDot}`} aria-label="Link menu"
        style={{ transform: `translate(-50%, -50%) translate(${x}px, ${y}px)`, background: String(p.style?.stroke ?? '#9aa3b0'), opacity: p.style?.opacity }}
        onClick={e => showMenu(e.clientX, e.clientY, linkMenu(+p.id, x, y, from => canvas().set({ search: { x, y, from } })))} />
    </EdgeLabelRenderer>
  </>;
});
