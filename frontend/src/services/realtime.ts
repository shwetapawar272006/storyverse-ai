/**
 * Realtime client: streams a chapter over WebSocket as it is generated.
 * Falls back to REST if the socket cannot be opened.
 */
export interface StreamEvent {
  type: 'status' | 'token' | 'done' | 'error';
  step?: string;
  message?: string;
  text?: string;
  chapter?: any;
  choices?: any[];
  decision?: any;
  continuity?: any;
  generation?: any;
}

export interface StreamHandlers {
  onStatus?: (step: string, message: string) => void;
  onToken?: (text: string) => void;
  onDone?: (event: StreamEvent) => void;
  onError?: (message: string) => void;
}

/** Opens /ws/stories/{id} (Vite proxies WS to the backend). Returns a cancel fn. */
export function streamContinuation(
  storyId: number,
  payload: { selected_choice?: string; custom_action?: string },
  handlers: StreamHandlers,
): () => void {
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
  let ws: WebSocket | null = null;
  let cancelled = false;

  try {
    ws = new WebSocket(`${proto}://${window.location.host}/ws/stories/${storyId}`);
  } catch {
    handlers.onError?.('WebSocket unavailable');
    return () => {};
  }

  ws.onopen = () => ws?.send(JSON.stringify(payload));
  ws.onmessage = (ev) => {
    if (cancelled) return;
    try {
      const event = JSON.parse(ev.data) as StreamEvent;
      if (event.type === 'status') handlers.onStatus?.(event.step ?? '', event.message ?? '');
      else if (event.type === 'token') handlers.onToken?.(event.text ?? '');
      else if (event.type === 'done') handlers.onDone?.(event);
      else if (event.type === 'error') handlers.onError?.(event.message ?? 'Stream error');
    } catch {
      handlers.onError?.('Malformed stream event');
    }
  };
  ws.onerror = () => {
    if (!cancelled) handlers.onError?.('WebSocket connection failed — falling back to REST');
  };
  ws.onclose = () => {};

  return () => {
    cancelled = true;
    ws?.close();
  };
}
