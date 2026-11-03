// Hand a file the page holds in memory to the browser to save, as if it had
// been linked to. The link is clicked and dropped at once; the object URL is
// released on the next turn so the download has started by then.

export function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

// Put text on the clipboard; true when it landed, false when the browser refused.
export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}
