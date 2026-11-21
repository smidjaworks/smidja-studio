// A file's bytes as base64, as the server takes an upload (a palette, a sound, a forge), or as a
// data URL a preview shows.

// The file as a `data:` URL; rejects with the reader's error.
export function dataUrlOf(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error ?? new Error(file.name));
    reader.readAsDataURL(file);
  });
}

// A data URL's base64 part: what follows `data:<type>,`.
export const base64Part = (dataUrl: string): string => dataUrl.replace(/^data:[^,]*,/, "");

export function base64Of(file: File): Promise<string> {
  return dataUrlOf(file).then(base64Part);
}
