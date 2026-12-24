// FinVeille — entre deux photos (étape 69) : l'objet tourne d'un mouvement continu avec peu d'images.
//
// tools/blender/photo.py --motion a mesuré, pour chaque photo, où va chaque point de l'objet quand il tourne. La carte
// graphique avance la photo d'avant, recule celle d'après, et mélange les deux : toutes les positions existent, sans
// calculer de lumière ni de volume. Un seul rectangle à dessiner : le moindre ordinateur y arrive.

const VERTEX = "attribute vec2 at; varying vec2 p; void main() { p = vec2(at.x, 1.0 - at.y); gl_Position = vec4(at * 2.0 - 1.0, 0.0, 1.0); }";
const FRAGMENT = `precision highp float;
varying vec2 p;
uniform sampler2D before, after, paths;
uniform vec2 most, sheet, cell, ka, kb;   // le plus long chemin ; la planche (colonnes, rangées) ; une demi-case ; les cases des deux photos
uniform float forth, back, mixed;
vec2 path(vec2 q, vec2 k) { return (texture2D(paths, (k + clamp(q, cell, 1.0 - cell)) / sheet).rg * 255.0 - 128.0) / 127.0 * most; }
vec4 moved(sampler2D photo, vec2 k, float by) {
  vec2 q = p;
  for (int i = 0; i < 4; i++) q = p - by * path(q, k);   // d'où vient le point qui arrive ici ?
  return texture2D(photo, q);
}
void main() { gl_FragColor = mix(moved(before, ka, forth), moved(after, kb, back), mixed); }`;

export class Morph {
  // `info` : spots.json (size, move, sheet, frames)
  constructor(canvas, info) {
    this.info = info;
    const gl = (this.gl = canvas.getContext("webgl", { alpha: true, premultipliedAlpha: true, antialias: false, depth: false, stencil: false }));
    if (!gl) throw new Error("webgl");
    const program = gl.createProgram();
    for (const [type, code] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, code);
      gl.compileShader(shader);
      gl.attachShader(program, shader);
    }
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program) || "webgl");
    gl.useProgram(program);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, 0, 1, 0, 0, 1, 1, 1]), gl.STATIC_DRAW);
    const at = gl.getAttribLocation(program, "at");
    gl.enableVertexAttribArray(at);
    gl.vertexAttribPointer(at, 2, gl.FLOAT, false, 0, 0);
    this.to = Object.fromEntries(["before", "after", "paths", "most", "sheet", "cell", "ka", "kb", "forth", "back", "mixed"]
      .map((name) => [name, gl.getUniformLocation(program, name)]));
    gl.uniform1i(this.to.before, 0);
    gl.uniform1i(this.to.after, 1);
    gl.uniform1i(this.to.paths, 2);
    gl.uniform2f(this.to.most, info.move, (info.move * info.size[0]) / info.size[1]);
    gl.uniform2f(this.to.sheet, ...info.sheet);
    this.photos = new Map();   // angle → texture
  }
  texture(bitmap, unit) {
    const { gl } = this, texture = gl.createTexture();
    gl.activeTexture(gl.TEXTURE0 + unit);
    gl.bindTexture(gl.TEXTURE_2D, texture);
    for (const [key, value] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR]])
      gl.texParameteri(gl.TEXTURE_2D, key, value);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, bitmap);
    return texture;
  }
  paths(bitmap) {
    const [columns, rows] = this.info.sheet;
    this.gl.uniform2f(this.to.cell, (0.5 * columns) / bitmap.width, (0.5 * rows) / bitmap.height);
    this.texture(bitmap, 2);
  }
  add(k, bitmap) { this.photos.set(k, this.texture(bitmap, 0)); }
  drop(k) { this.gl.deleteTexture(this.photos.get(k)); this.photos.delete(k); }
  // L'objet à l'angle `at` (compté en photos), entre les photos `a` et `b` ; `forth` et `back` : leurs distances à `at`
  draw(a, b, forth, back) {
    const { gl, to } = this, columns = this.info.sheet[0];
    gl.viewport(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight);
    for (const [unit, k] of [[0, a], [1, b]]) { gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, this.photos.get(k)); }
    gl.uniform2f(to.ka, a % columns, Math.floor(a / columns));
    gl.uniform2f(to.kb, b % columns, Math.floor(b / columns));
    gl.uniform1f(to.forth, forth);
    gl.uniform1f(to.back, -back);
    gl.uniform1f(to.mixed, a === b ? 0 : forth / (forth + back));
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  }
  close() { this.photos.clear(); this.gl.getExtension("WEBGL_lose_context")?.loseContext(); }
}
