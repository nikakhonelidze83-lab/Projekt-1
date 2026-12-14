// Füllt gemeinsame Felder (Markenname, Texte, Fußzeilen-Links) aus config.js.
(function () {
  var c = window.FUNNEL_CONFIG || {};
  document.querySelectorAll("[data-feld]").forEach(function (el) {
    var wert = c[el.getAttribute("data-feld")];
    if (typeof wert === "string") el.textContent = wert;
  });
  var imp = document.getElementById("impressum-link");
  var ds = document.getElementById("datenschutz-link");
  if (imp) imp.href = c.impressumLink || "impressum.html";
  if (ds) ds.href = c.datenschutzLink || "datenschutz.html";
})();
