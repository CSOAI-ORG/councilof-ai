// @vitest-environment jsdom
import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import Contact from './Contact';
import { CONTACT_MAILBOX } from '@/lib/buying';

let host: HTMLDivElement;
let root: Root;
let clipboardDescriptor: PropertyDescriptor | undefined;

beforeEach(async () => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  vi.stubGlobal('IntersectionObserver', class {
    observe() {}
    unobserve() {}
    disconnect() {}
  });
  clipboardDescriptor = Object.getOwnPropertyDescriptor(navigator, 'clipboard');
  window.history.replaceState(null, '', '/contact/?arm=pilot');
  host = document.createElement('div');
  document.body.append(host);
  root = createRoot(host);
  await act(async () => { root.render(<Contact />); });
});

afterEach(async () => {
  await act(async () => { root.unmount(); });
  host.remove();
  if (clipboardDescriptor) {
    Object.defineProperty(navigator, 'clipboard', clipboardDescriptor);
  } else {
    Reflect.deleteProperty(navigator, 'clipboard');
  }
  window.history.replaceState(null, '', '/');
  vi.unstubAllGlobals();
});

function copyArea() {
  return host.querySelector<HTMLTextAreaElement>('#contact-copy-draft')!;
}

function copyButton() {
  return host.querySelector<HTMLButtonElement>('[data-testid="contact-copy-button"]')!;
}

function expectManualCopy() {
  const area = copyArea();
  expect(area.closest('details')?.open).toBe(true);
  expect(document.activeElement).toBe(area);
  expect(area.selectionStart).toBe(0);
  expect(area.selectionEnd).toBe(area.value.length);
  expect(area.value).toContain('Evidence Replay Pilot');
}

describe('Contact manual copy recovery', () => {
  it('opens and selects the whole draft when clipboard permission is denied', async () => {
    const writeText = vi.fn().mockRejectedValue(new Error('Permission denied'));
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText } });
    expect(copyArea().closest('details')?.open).toBe(false);
    expect(host.querySelector('[data-testid="contact-compose-link"]')).toBeNull();

    await act(async () => { copyButton().click(); });

    expect(writeText).toHaveBeenCalledExactlyOnceWith(copyArea().value);
    expectManualCopy();
  });

  it('opens and selects a long draft through the primary form action', async () => {
    const message = host.querySelector<HTMLTextAreaElement>('#contact-message')!;
    const longMessage = 'fictional pilot scope '.repeat(140);
    const setValue = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value')!.set!;
    await act(async () => {
      setValue.call(message, longMessage);
      message.dispatchEvent(new Event('input', { bubbles: true }));
    });
    const button = host.querySelector<HTMLButtonElement>('[data-testid="contact-submit-button"]')!;
    await act(async () => {
      button.form!.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    });

    expectManualCopy();
    expect(copyArea().value).toContain(longMessage);
    expect(window.location.search).toBe('?arm=pilot');
    const link = host.querySelector<HTMLAnchorElement>('[data-testid="contact-compose-link"]')!;
    const email = new URL(link.href);
    expect(email.pathname).toBe(CONTACT_MAILBOX);
    expect(email.searchParams.get('subject')).toBe('Evidence Replay Pilot — written scope request');
    expect([...email.searchParams.keys()]).toEqual(['subject']);
    expect(host.querySelector('#contact-email-handoff')?.textContent).toContain('opens without your enquiry');

    await act(async () => {
      setValue.call(message, 'A short revised scope.');
      message.dispatchEvent(new Event('input', { bubbles: true }));
    });
    expect(host.querySelector('[data-testid="contact-compose-link"]')).toBeNull();
    expect(copyArea().value).toContain('A short revised scope.');
    expect(copyArea().value).not.toContain(longMessage);
    expect(button.textContent).toContain('Open email draft');
  });

  it('confirms a successful clipboard copy without opening the manual control', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText } });

    await act(async () => { copyButton().click(); });

    expect(writeText).toHaveBeenCalledExactlyOnceWith(copyArea().value);
    expect(copyArea().closest('details')?.open).toBe(false);
    expect(host.querySelector('[role="status"]')?.textContent).toContain('Nothing has been sent.');
  });
});
