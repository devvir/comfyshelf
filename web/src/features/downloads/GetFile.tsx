// A file the app knows where to get: Download, then its progress while it comes (the top bar's Downloads lists it
// too). The same control wherever a missing file is named (Workflows, Enhance, New task, the canvas). Someone who
// may not download sees where the file comes from instead. A file the archive or backup folder holds is restored from there
// instead: faster, and the same file.
import { useArchive, useDownloads } from '../../api/queries';
import { baseName } from '../../lib/format';
import { Button, DownloadLink, Text } from '../../ui';
import { ModelMove } from '../archive/ModelMove';
import { useAccess } from '../access/AccessGate';
import { download } from '../manager/actions';
import { DownloadProgress, held } from './pausing';

/** folder: under the models folder (loras, ultralytics/bbox). */
export function GetFile({ url, folder, file }: { url: string | null | undefined; folder: string | null | undefined; file: string }) {
  const { data: access } = useAccess();
  const root = !access?.user || access.user.role === 'root';
  const { data: dl } = useDownloads(root);
  const { data: arch } = useArchive();
  const stored = arch?.configured ? arch.archived.find(x => !x.on_disk && baseName(x.rel) === baseName(file)) : undefined;
  if (stored) return root ? <ModelMove rel={stored.rel} file={stored.rel} kept={arch!.kept.includes(baseName(stored.rel))} onDisk={false} />
    : <Text span size="sm">{`In the ${arch!.role ?? 'archive'}`}</Text>;
  if (!url) return null;
  if (!root || !folder) return <DownloadLink url={url} folder={folder && `models/${folder}`} file={file} />;
  const d = dl?.find(x => held(x) && x.filename === file && x.folder === folder);
  return d ? <DownloadProgress d={d} w={100} />
    : <Button size="xs" tone="primary" title={url} onClick={() => void download(url, folder, file)}>Download</Button>;
}
