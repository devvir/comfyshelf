// What to show when the engine isn't answering: a calm wait while it starts up (every start takes a while), a
// warning when it is down. Nothing when it answers.
import { Hint, Notice, ProgressBar } from '../atoms';

export interface EngineConn { ok: boolean; error?: string | null; starting?: boolean }

export function EngineNotice({ conn, className }: { conn: EngineConn | undefined; className?: string }) {
  if (!conn || conn.ok) return null;
  if (conn.starting) return <Hint className={className}><span style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
    <ProgressBar w={60} value={100} animated />The engine is starting. This takes a minute.</span></Hint>;
  return <Notice tone="warn" className={className}>The engine is not answering. {conn.error ?? ''}</Notice>;
}
