// Catches a render error inside one page so the sidebar and other pages keep working.
import { Component, type ReactNode } from "react";
import { Card, ErrorState } from "./ui";

export class PageBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state = { error: null as Error | null };

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  render() {
    if (this.state.error) {
      return (
        <Card>
          <ErrorState
            message={`This page could not be shown (${this.state.error.message}). Check that the warehouse is loaded (python -m etl.load) and mining has run (python -m mining.run).`}
            onRetry={() => this.setState({ error: null })}
          />
        </Card>
      );
    }
    return this.props.children;
  }
}
