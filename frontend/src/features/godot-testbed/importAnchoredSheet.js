import { processImage } from '../workspace/workspaceApi.js';
import { SLOT_DEFINITIONS_3_ROWS } from './slotDefinitions.js';
import { stitchSlotsToSheet } from './spriteSheets.js';

async function decodeSheetImage(url) {
  const image = new Image();
  image.src = url;
  await image.decode();
  return image;
}

/** Cắt và căn neo bằng Workspace rồi ghép về định dạng sheet gộp của Testbed. */
export async function importAnchoredSheet(file, signal) {
  const response = await processImage(file, 'slice-sheet', {
    rows: 3,
    columns: 5,
    auto_anchor: true,
    output: 'json',
  }, signal);
  const { frames } = await response.json();
  if (!Array.isArray(frames) || frames.length !== SLOT_DEFINITIONS_3_ROWS.length ||
      frames.some((frame) => typeof frame?.png !== 'string' || !frame.png)) {
    throw new Error('Sprite Sheet cần đủ 15 khung hình sau khi cắt.');
  }

  const slots = await Promise.all(frames.map(async (frame, index) => {
    const url = 'data:image/png;base64,' + frame.png;
    const img = await decodeSheetImage(url);
    return [SLOT_DEFINITIONS_3_ROWS[index].id, { img }];
  }));
  signal?.throwIfAborted();
  const sheet = stitchSlotsToSheet(Object.fromEntries(slots));
  return {
    sheetImage: await decodeSheetImage(sheet.dataUrl),
    sheetUrl: sheet.dataUrl,
    rows: sheet.rows,
    columns: sheet.columns,
    cellWidth: sheet.cellW,
    cellHeight: sheet.cellH,
  };
}
