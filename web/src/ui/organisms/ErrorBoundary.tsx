// A part that breaks shows what broke, instead of a blank page; the rest keeps working. A window that breaks is
// reported in a window of its own, where it was, with a way to close it.
import { Component, type ErrorInfo, type ReactNode } from 'react';
import { Button, Group, Notice, Text } from '../atoms';
import { Dialog, DialogBody } from './Dialog';

interface Props { children: ReactNode; name: string; window?: boolean; onClose?: () => void }

export class ErrorBoundary extends Component<Props, { error: Error | null }> {
  state = { error: null as Error | null };
  static getDerivedStateFromError(error: Error) { return { error }; }
  componentDidCatch(error: Error, info: ErrorInfo) { console.error(`${this.props.name} stopped working`, error, info.componentStack); }
  render() {
    const { error } = this.state;
    if (!error) return this.props.children;
    const again = () => this.setState({ error: null });
    const close = this.props.onClose && (() => { this.props.onClose!(); again(); });
    const what = <Text size="xs" c="dimmed" ff="monospace" mt={4} style={{ wordBreak: 'break-word' }}>{String(error.message || error)}</Text>;
    if (this.props.window) {
      return <Dialog opened onClose={close ?? again} title={`${this.props.name} stopped working`} size={480}>
        <DialogBody>
          <Text size="sm">Try again, or reload the page.</Text>
          {what}
          <Group justify="flex-end" mt="md">
            {close && <Button tone="default" onClick={close}>Close</Button>}
            <Button tone="primary" onClick={again}>Try again</Button>
          </Group>
        </DialogBody>
      </Dialog>;
    }
    return <div style={{ margin: 16 }}><Notice title={`${this.props.name} stopped working.`}>
      Try again, or reload the page.
      {what}
      <Button size="compact-sm" mt="sm" onClick={again}>Try again</Button>
    </Notice></div>;
  }
}
