import React, { useRef, useState } from "react";
import { droppedFiles } from "./api";

const hoopCenter = { x: 0.5, y: 0.665 };

export function FunModeUpload({
  files,
  phase,
  onSelect,
  onMiss,
  onChooseFiles,
  onChooseFolder,
}) {
  const hoop = useRef(null);
  const dropCard = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [overDropCard, setOverDropCard] = useState(false);
  const busy = phase === "validating" || phase === "analyzing";
  const uploadStatus =
    phase === "error" ? "failed" : busy ? "pending" : "complete";
  const mainFile = files[0];
  const totalSize = files.reduce((sum, file) => sum + file.size, 0);

  function isOverHoop(x, y) {
    const bounds = hoop.current?.getBoundingClientRect();
    if (!bounds) return false;
    const dx =
      (x - (bounds.left + bounds.width * hoopCenter.x)) / (bounds.width * 0.19);
    const dy =
      (y - (bounds.top + bounds.height * hoopCenter.y)) /
      (bounds.height * 0.09);
    return dx * dx + dy * dy <= 1;
  }

  function handleDragOver(event) {
    if (!Array.from(event.dataTransfer.types).includes("Files")) return;
    event.preventDefault();
    if (busy) return;
    event.dataTransfer.dropEffect = "copy";
    setDragging(true);
    const dropBounds = dropCard.current?.getBoundingClientRect();
    setOverDropCard(
      !!dropBounds &&
        event.clientX >= dropBounds.left &&
        event.clientX <= dropBounds.right &&
        event.clientY >= dropBounds.top &&
        event.clientY <= dropBounds.bottom,
    );
  }

  async function handleDrop(event) {
    event.preventDefault();
    setDragging(false);
    setOverDropCard(false);
    if (busy) return;

    const bounds = dropCard.current?.getBoundingClientRect();
    const droppedOnCard =
      !!bounds &&
      event.clientX >= bounds.left &&
      event.clientX <= bounds.right &&
      event.clientY >= bounds.top &&
      event.clientY <= bounds.bottom;
    const droppedInHoop = isOverHoop(event.clientX, event.clientY);

    try {
      const selected = await droppedFiles(Array.from(event.dataTransfer.items));
      if (!selected.length) {
        onMiss("No files found. Try dropping the skill folder again.");
        return;
      }
      if (!droppedOnCard && !droppedInHoop) {
        onMiss("Drop the file into the basket to upload it.");
        return;
      }
      await onSelect(selected);
    } catch (error) {
      onMiss(error.message);
    }
  }

  function handleDragLeave(event) {
    if (event.currentTarget.contains(event.relatedTarget)) return;
    setDragging(false);
    setOverDropCard(false);
  }

  const stageClass = [
    "fun-stage",
    dragging && "is-dragging",
    overDropCard && "over-drop-card",
    busy && "is-uploading",
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <div className="fun-mode-upload">
      <div
        className={stageClass}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
      >
        <div ref={dropCard} className="fun-drop-card">
          <svg
            className="fun-upload-icon"
            viewBox="0 0 24 24"
            aria-hidden="true"
          >
            <path d="M12 16V4m0 0L7 9m5-5 5 5M5 15v4h14v-4" />
          </svg>
          <strong>Drop files here</strong>
          <span>or take the shot</span>
        </div>

        <div
          ref={hoop}
          className="fun-hoop"
          aria-label="Basketball hoop drop target"
        >
          <svg viewBox="0 0 250 230" aria-hidden="true">
            <g transform="translate(-19 0)">
              <path className="fun-backboard" d="M78 32h132v97H78z" />
              <path className="fun-backboard-mark" d="M112 85h65v43h-65z" />
              <path className="fun-hoop-arm" d="M144 128v22" />
              <ellipse className="fun-rim" cx="144" cy="153" rx="48" ry="10" />
              <path
                className="fun-net"
                d="M97 153 112 204 144 218 176 204 191 153 M106 155 124 210 M122 157 135 214 M144 158v59 M166 157 153 214 M182 155 164 210 M103 174 185 191 M109 192 177 205"
              />
            </g>
          </svg>
        </div>

        {!files.length && !dragging && (
          <div className="fun-idle-file" aria-hidden="true">
            <svg viewBox="0 0 32 38">
              <path d="M5 2h15l8 8v26H5z" />
              <path d="M20 2v9h8M10 19h13M10 24h13M10 29h9" />
            </svg>
            <span>SKILL.md</span>
          </div>
        )}

        {files.length > 0 && (
          <div className={`fun-upload-status ${uploadStatus}`}>
            <span className="fun-file-badge" aria-hidden="true">
              {phase === "error" ? "!" : busy ? "↑" : "✓"}
            </span>
            <span className="fun-file-details">
              <strong>{mainFile?.name || "Skill files"}</strong>
              <small>
                {files.length > 1 ? `${files.length} files · ` : ""}
                {(totalSize / (1024 * 1024)).toFixed(1)} MB
              </small>
            </span>
            <span className="fun-upload-state">
              {busy
                ? "Uploading…"
                : phase === "error"
                  ? "Needs attention"
                  : "Ready"}
              {busy && <i />}
            </span>
          </div>
        )}

        {!files.length && !dragging && (
          <div className="fun-picker-links">
            <button type="button" onClick={onChooseFiles} disabled={busy}>
              Choose files
            </button>
            <span>·</span>
            <button type="button" onClick={onChooseFolder} disabled={busy}>
              Choose folder
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
