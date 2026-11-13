/** Save a Blob from an authenticated API response as a file download. */
export function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

/** Locale date-time used across the workspace. */
export function formatDate(value: string) {
  return new Date(value).toLocaleString();
}
