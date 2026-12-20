// A compact shelf view built from the placement records returned by the API.
export async function drawShelfPreview(canvas, data) {
  try {
    const THREE = await import('./node_modules/three/build/three.module.js');
    const renderer = new THREE.WebGLRenderer({antialias: true, preserveDrawingBuffer: true});
    const scene = new THREE.Scene();
    const resources = [];
    try {
      renderer.setSize(900, 600);
      scene.background = new THREE.Color('#394a41');
      const camera = new THREE.OrthographicCamera(-3.3, 3.3, 2.2, -2.2, 0.1, 30);
      camera.position.set(0, 1.5, 9);
      camera.lookAt(0, 0, 0);
      scene.add(new THREE.HemisphereLight(0xfff5df, 0xb5c4ba, 2.2));
      const light = new THREE.DirectionalLight(0xfff4dd, 2);
      light.position.set(-3, 5, 6);
      scene.add(light);
      const material = color => {
        const mat = new THREE.MeshStandardMaterial({color});
        resources.push(mat);
        return mat;
      };
      const box = (w, h, d, x, y, z, mat) => {
        const geometry = new THREE.BoxGeometry(w, h, d);
        resources.push(geometry);
        const mesh = new THREE.Mesh(geometry, mat);
        mesh.position.set(x, y, z);
        scene.add(mesh);
        return mesh;
      };
      const shelf = material('#a8ac92');
      const back = material('#596b5f');
      box(6.5, 4.3, .1, 0, 0, -.55, back);
      for (let r = 0; r < 3; r++) {
        const y = 1.2 - r * 1.2;
        box(6.4, .08, .95, 0, y - .48, -.04, shelf);
        for (let c = 0; c < 3; c++) {
          const cell = data.cells[r * 3 + c];
          if (!cell.exists) continue;
          const name = cell.center ? data.proposedName : cell.name;
          const label = document.createElement('canvas');
          label.width = 256;
          label.height = 192;
          const ctx = label.getContext('2d');
          const palette = ['#d4ae73', '#9ebac2', '#b2c69a', '#c4a4a0', '#b9b4d2'];
          let hash = 0;
          for (const char of name || '') hash = (hash * 31 + char.charCodeAt(0)) >>> 0;
          ctx.fillStyle = cell.center ? '#e5bb63' : palette[hash % palette.length];
          ctx.fillRect(0, 0, 256, 192);
          ctx.fillStyle = '#fff8e5';
          ctx.fillRect(8, 42, 240, 110);
          ctx.fillStyle = '#24382e';
          ctx.font = 'bold 31px Tahoma, Arial, sans-serif';
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.direction = 'rtl';
          ctx.fillText(name || '', 128, 97, 224);
          const texture = new THREE.CanvasTexture(label);
          texture.colorSpace = THREE.SRGBColorSpace;
          resources.push(texture);
          const front = new THREE.MeshBasicMaterial({map: texture});
          resources.push(front);
          const body = material(cell.center ? '#e5bb63' : palette[hash % palette.length]);
          const faces = [body, body, body, body, front, body];
          for (let f = 0; f < 3; f++) {
            box(.48, .79, .35, (c - 1) * 2.1 + (f - 1) * .53, y - .035, .08, faces);
          }
          if (cell.center) {
            const outline = material('#ffd15e');
            box(1.7, .035, .035, 0, .45, .29, outline);
            box(1.7, .035, .035, 0, -.49, .29, outline);
            box(.035, .95, .035, -.85, -.02, .29, outline);
            box(.035, .95, .035, .85, -.02, .29, outline);
          }
        }
      }
      renderer.render(scene, camera);
      canvas.width = 900;
      canvas.height = 600;
      canvas.getContext('2d').drawImage(renderer.domElement, 0, 0);
      return;
    } finally {
      resources.forEach(item => item.dispose());
      renderer.dispose();
      renderer.forceContextLoss();
    }
  } catch {
    drawShelfDiagram(canvas, data);
  }
}

function drawShelfDiagram(canvas, data) {
  const width = 900, height = 600;
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  const fill = (x, y, w, h, color) => {
    ctx.fillStyle = color;
    ctx.fillRect(x, y, w, h);
  };
  const polygon = (points, color) => {
    ctx.fillStyle = color;
    ctx.beginPath();
    points.forEach(([x, y], i) => i ? ctx.lineTo(x, y) : ctx.moveTo(x, y));
    ctx.closePath();
    ctx.fill();
  };
  fill(0, 0, width, height, '#283d35');
  fill(25, 18, 850, 564, '#526559');
  fill(42, 30, 816, 535, '#394a41');
  const colors = ['#b2c69a', '#d2ad75', '#9ebac2', '#c4a4a0', '#b9b4d2'];
  const colorFor = name => {
    let hash = 0;
    for (const char of name || '') hash = (hash * 31 + char.charCodeAt(0)) >>> 0;
    return colors[hash % colors.length];
  };
  const label = (name, x, y, maxWidth) => {
    ctx.direction = 'rtl';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = 'bold 22px Tahoma, Arial, sans-serif';
    ctx.fillStyle = '#24382e';
    const words = (name || '').split(' ');
    const lines = [];
    let line = '';
    for (const word of words) {
      const next = line ? line + ' ' + word : word;
      if (line && ctx.measureText(next).width > maxWidth) {
        lines.push(line);
        line = word;
      } else line = next;
    }
    if (line) lines.push(line);
    lines.slice(0, 3).forEach((text, i, shown) => {
      ctx.fillText(text, x, y + (i - (shown.length - 1) / 2) * 25, maxWidth);
    });
  };
  for (let r = 0; r < 3; r++) {
    const top = 36 + r * 176;
    for (let c = 0; c < 3; c++) {
      const cell = data.cells[r * 3 + c];
      const x = 56 + c * 266;
      const name = cell.center ? data.proposedName : cell.name;
      if (!cell.exists) {
        ctx.fillStyle = '#a4b0a7';
        ctx.font = '20px Tahoma, Arial, sans-serif';
        ctx.textAlign = 'center';
        ctx.direction = 'rtl';
        ctx.fillText('خارج از قفسه', x + 120, top + 82);
        continue;
      }
      polygon([[x + 24, top + 24], [x + 42, top + 10], [x + 229, top + 10], [x + 211, top + 24]], '#d6d7bd');
      polygon([[x + 211, top + 24], [x + 229, top + 10], [x + 229, top + 131], [x + 211, top + 145]], '#788b74');
      fill(x + 24, top + 24, 187, 121, cell.center ? '#f3d28b' : colorFor(name));
      fill(x + 36, top + 52, 163, 72, '#fff8e5');
      label(name, x + 117, top + 88, 153);
      if (cell.center) {
        ctx.strokeStyle = '#ffd15e';
        ctx.lineWidth = 6;
        ctx.strokeRect(x + 12, top + 2, 228, 151);
      }
    }
    fill(40, top + 153, 820, 9, '#b8b59b');
    fill(40, top + 162, 820, 10, '#71816e');
  }
}
