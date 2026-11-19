export async function request(path, files, signal) {
  const body = new FormData();
  files.forEach((file) =>
    body.append(
      "files",
      file,
      file.relativePath || file.webkitRelativePath || file.name,
    ),
  );
  const response = await fetch(`/api/${path}`, {
    method: "POST",
    body,
    signal,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok)
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "The request could not be completed. Please try again.",
    );
  return data;
}

// Directory drops retain paths and read all batches, not just the first 100 entries.
export async function droppedFiles(items) {
  async function walk(entry, prefix = "") {
    if (entry.isFile) {
      const file = await new Promise((resolve, reject) =>
        entry.file(resolve, reject),
      );
      file.relativePath = prefix + file.name;
      return [file];
    }
    const reader = entry.createReader();
    let result = [],
      batch;
    do {
      batch = await new Promise((resolve, reject) =>
        reader.readEntries(resolve, reject),
      );
      for (const child of batch)
        result.push(...(await walk(child, prefix + entry.name + "/")));
      if (result.length > 100)
        throw new Error("Choose no more than 100 files.");
    } while (batch.length);
    return result;
  }
  const result = [];
  for (const item of items) {
    const entry = item.webkitGetAsEntry?.();
    if (entry) result.push(...(await walk(entry)));
    else if (item.kind === "file") result.push(item.getAsFile());
  }
  return result.filter(Boolean);
}
