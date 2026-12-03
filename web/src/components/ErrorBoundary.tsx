// A part that breaks shows what broke, instead of a blank page; the rest keeps working.
import { Component, type ReactNode } from 'react';
import { Alert, Button } from '@mantine/core';

export class ErrorBoundary extends Component<{ children: ReactNode; name: string }, { error: Error | null }> {
  state = { error: null as Error | null };
  static getDerivedStateFromError(error: Error) { return { error }; }
  render() {
    if (!this.state.error) return this.props.children;
    return <Alert color="red" title={`${this.props.name} stopped working`} m="md">
      {this.state.error.message}<br />
      <Button size="compact-sm" mt="sm" onClick={() => this.setState({ error: null })}>Try again</Button>
    </Alert>;
  }
}
