import "@testing-library/jest-dom/vitest";

if (typeof Blob !== "undefined" && typeof Blob.prototype.text !== "function") {
  Blob.prototype.text = function text(): Promise<string> {
    return new Promise<string>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => {
        const buf = reader.result;
        if (buf instanceof ArrayBuffer) {
          resolve(new TextDecoder("utf-8", { ignoreBOM: true }).decode(buf));
        } else {
          resolve(String(buf ?? ""));
        }
      };
      reader.onerror = () =>
        reject(reader.error ?? new Error("Blob metin okuma hatası"));
      reader.readAsArrayBuffer(this);
    });
  };
}
