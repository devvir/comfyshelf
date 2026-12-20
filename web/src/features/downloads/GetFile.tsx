// A file the app knows where to get: Download, then its progress while it comes (the top bar's Downloads lists it
// too). The same control wherever a missing file is named (Workflows, Enhance, the canvas). Someone who may not
// download sees where the file comes from instead.
import { useDownloads } from '../../api/queries';
import { Button, DownloadLink } from '../../ui';
import { useAccess } from '../access/AccessGate';
import { download } from '../manager/actions';
import { DownloadProgress, held } from './pausing';

/** folder: under the models folder (loras, ultralytics/bbox). */
export function GetFile({ url, folder, file }: { url: string | null | undefined; folder: string | null | undefined; file: string }) {
  const { data: access } = useAccess();
  const root = !access?.user || access.user.role === 'root';
  const { data: dl } = useDownloads(root);
  if (!url) return null;
  if (!root || !folder) return <DownloadLink url={url} folder={folder && `models/${folder}`} file={file} />;
  const d = dl?.find(x => held(x) && x.filename === file && x.folder === folder);
  return d ? <DownloadProgress d={d} w={100} />
    : <Button size="xs" tone="primary" title={url} onClick={() => void download(url, folder, file)}>Download</Button>;
}
