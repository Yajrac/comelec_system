/* Large photos of the ID or the selfie are made smaller in the browser before anything else sees them:
 * faster uploads on slow connections, and well under the 10 MB limit. PDFs are left as they are.
 * Runs first (capture phase), then lets the page's own checks see the smaller file. */
(() => {
  if (window.imageCompress) return;
  const FIELDS = new Set(['valid_id_document', 'photo']);
  const BIG = 1.5 * 1024 * 1024;  // photos above this are made smaller
  const MAX_SIDE = 2000;          // pixels on the longest side: still sharp enough to read an ID
  const QUALITY = 0.85;
  const isPhoto = file => /^image\/(jpeg|png)$/.test(file?.type || '');

  async function load(file) {
    if (window.createImageBitmap) {
      try { return await createImageBitmap(file, { imageOrientation: 'from-image' }); } catch { /* fall back */ }
    }
    return new Promise((resolve, reject) => {
      const url = URL.createObjectURL(file);
      const image = new Image();
      image.onload = () => { URL.revokeObjectURL(url); resolve(image); };
      image.onerror = () => { URL.revokeObjectURL(url); reject(new Error('unreadable')); };
      image.src = url;
    });
  }

  /** A smaller JPEG of a large photo, or the same file when it is small, not a photo, or cannot be read. */
  async function shrink(file) {
    if (!isPhoto(file) || file.size <= BIG) return file;
    const image = await load(file);
    const width = image.width || image.naturalWidth;
    const height = image.height || image.naturalHeight;
    const scale = Math.min(1, MAX_SIDE / Math.max(width, height));
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    const context = canvas.getContext('2d');
    context.fillStyle = '#ffffff';                       // a transparent PNG becomes white, not black
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    image.close?.();
    const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', QUALITY));
    if (!blob || blob.size >= file.size) return file;
    const name = file.name.replace(/\.(png|jpe?g)$/i, '') + '.jpg';
    return new File([blob], name, { type: 'image/jpeg', lastModified: file.lastModified });
  }

  document.addEventListener('change', async event => {
    const input = event.target;
    if (!(input instanceof HTMLInputElement) || input.type !== 'file' || !FIELDS.has(input.name)) return;
    if (input.dataset.compressed === '1') { delete input.dataset.compressed; return; }  // our own second event
    const file = input.files?.[0];
    if (!isPhoto(file) || file.size <= BIG) return;
    event.stopImmediatePropagation();   // the page's checks wait for the smaller file
    let smaller = file;
    try { smaller = await shrink(file); } catch { /* keep the original */ }
    if (smaller !== file) {
      const transfer = new DataTransfer();
      transfer.items.add(smaller);
      input.files = transfer.files;
    }
    input.dataset.compressed = '1';
    input.dispatchEvent(new Event('change', { bubbles: true }));
  }, true);

  window.imageCompress = { shrink };
})();
