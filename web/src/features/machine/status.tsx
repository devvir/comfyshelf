// The machine in the status bar: its processors and memory, and the disks ComfyShelf uses.
import type { StatusDef } from '../../app/status';
import { Disks } from './Disks';
import { MachineLoad } from './Load';

export const status: StatusDef[] = [
  { id: 'load', order: 50, side: 'end', View: MachineLoad },
  { id: 'disks', order: 60, side: 'end', View: Disks },
];
