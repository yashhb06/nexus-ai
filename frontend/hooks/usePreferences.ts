"use client";

import { useSyncExternalStore } from "react";

export interface Preferences {
  speakAnswers: boolean;
  speechRate: number;
  speechLanguage: string;
  notifyWhenHidden: boolean;
}

const KEY = "nexus.preferences";
const DEFAULTS: Preferences = {
  speakAnswers: false,
  speechRate: 1,
  speechLanguage: "en-IN",
  notifyWhenHidden: false,
};

let cached: Preferences | null = null;
const listeners = new Set<() => void>();

function read(): Preferences {
  if (!cached) {
    try {
      cached = { ...DEFAULTS, ...JSON.parse(localStorage.getItem(KEY) ?? "{}") };
    } catch {
      cached = DEFAULTS; // storage blocked or corrupt
    }
  }
  return cached as Preferences;
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function setPreferences(change: Partial<Preferences>) {
  cached = { ...read(), ...change };
  try {
    localStorage.setItem(KEY, JSON.stringify(cached));
  } catch {
    // Still applies until the page is closed.
  }
  listeners.forEach((listener) => listener());
}

/** Per-browser preferences, shared by every component that uses them. */
export function usePreferences(): Preferences {
  return useSyncExternalStore(subscribe, read, () => DEFAULTS);
}
