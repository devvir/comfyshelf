// A part that breaks shows what broke, instead of a blank page; the rest keeps working.
import { Component, type ReactNode } from 'react';
import { Button, Notice } from '../atoms';

export class ErrorBoundary extends Component<{ children: ReactNode; name: string }, { error: Error | null }> {
  state = { error: null as Error | null };
  static getDerivedStateFromError(error: Error) { return { error }; }
  render() {
    if (!this.state.error) return this.props.children;
    return <div style={{ margin: 16 }}><Notice title={`${this.props.name} stopped working.`}>
      Try again, or reload the page.<br />
      <Button size="compact-sm" mt="sm" onClick={() => this.setState({ error: null })}>Try again</Button>
    </Notice></div>;
  }
}
