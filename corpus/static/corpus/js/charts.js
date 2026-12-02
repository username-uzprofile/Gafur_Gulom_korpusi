function downloadChart(canvasId, name) {
  var src = document.getElementById(canvasId);
  var c = document.createElement("canvas");
  c.width = src.width; c.height = src.height;
  var x = c.getContext("2d");
  x.fillStyle = "#fff"; x.fillRect(0, 0, c.width, c.height);
  x.drawImage(src, 0, 0);
  var a = document.createElement("a");
  a.href = c.toDataURL("image/png"); a.download = name + ".png"; a.click();
}
var PALETTE = ["#2c5282","#3182ce","#63b3ed","#38a169","#d69e2e","#dd6b20","#e53e3e","#805ad5","#d53f8c","#319795","#718096","#a0aec0","#4a5568","#2b6cb0","#9f7aea","#ed8936"];
