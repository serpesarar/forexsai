"use client";

import { buildApiUrl } from "../api/base";
import { authenticatedFetch } from "../api/authenticatedFetch";
import type { PushPreferences } from "./mobileStore";
import { getDeviceMetadata } from "./nativeBridge";

export async function registerMobilePushToken(
  token: string,
  preferences: PushPreferences
): Promise<{ success: boolean; message?: string }> {
  const meta = await getDeviceMetadata();
  const res = await authenticatedFetch(buildApiUrl("/api/mobile/devices/register"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      token,
      platform: meta.platform,
      device_model: meta.model,
      os_version: meta.osVersion,
      app_version: meta.appVersion,
      preferences,
    }),
  });
  if (!res.ok) {
    throw new Error("Push device registration failed");
  }
  return res.json();
}

export async function updateMobilePushPreferences(
  token: string,
  preferences: PushPreferences
): Promise<{ success: boolean }> {
  const res = await authenticatedFetch(buildApiUrl("/api/mobile/devices/preferences"), {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token, preferences }),
  });
  if (!res.ok) {
    throw new Error("Failed to save notification preferences");
  }
  return res.json();
}

export async function unregisterMobilePushToken(token: string): Promise<void> {
  await authenticatedFetch(
    buildApiUrl(`/api/mobile/devices/${encodeURIComponent(token)}`),
    { method: "DELETE" }
  ).catch(() => {});
}

export async function sendTestPushNotification(token: string): Promise<{
  success: boolean;
  mode?: string;
  message?: string;
}> {
  const res = await authenticatedFetch(buildApiUrl("/api/mobile/devices/test-push"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token }),
  });
  if (!res.ok) {
    throw new Error("Test push request failed");
  }
  return res.json();
}

export async function deleteUserAccount(password?: string): Promise<{
  success: boolean;
  message: string;
}> {
  const res = await authenticatedFetch(buildApiUrl("/api/auth/account"), {
    method: "DELETE",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ confirm: true, password: password || undefined }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data?.detail || data?.message || "Account deletion failed");
  }
  return data;
}
