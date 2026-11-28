(function () {
  function put(url, file, contentType, onProgress) {
    return new Promise(function (resolve, reject) {
      var xhr = new XMLHttpRequest();
      xhr.open("PUT", url);
      xhr.setRequestHeader("Content-Type", contentType);
      xhr.upload.onprogress = function (e) {
        if (e.lengthComputable) onProgress(Math.round((e.loaded / e.total) * 100));
      };
      xhr.onload = function () {
        if (xhr.status >= 200 && xhr.status < 300) resolve();
        else reject(new Error("Storage rejected the upload (HTTP " + xhr.status + "). Check the R2 bucket CORS settings."));
      };
      xhr.onerror = function () {
        reject(new Error("Could not reach storage. Check your connection and the R2 bucket CORS settings."));
      };
      xhr.send(file);
    });
  }

  function hidden(form, name, value) {
    var input = document.createElement("input");
    input.type = "hidden";
    input.name = name;
    input.value = value;
    form.appendChild(input);
  }

  document.querySelectorAll("form[data-direct]").forEach(function (form) {
    form.addEventListener("submit", async function (event) {
      if (form.dataset.ready) return;
      event.preventDefault();
      var status = form.querySelector("[data-progress]");
      var button = form.querySelector("button[type=submit], button:not([type])");
      var token = form.querySelector("input[name=csrf_token]").value;
      var inputs = Array.prototype.filter.call(form.querySelectorAll("input[type=file][data-kind]"), function (i) {
        return i.files.length > 0;
      });
      if (button) button.disabled = true;
      try {
        var direct = null;
        for (var n = 0; n < inputs.length && direct !== false; n++) {
          var input = inputs[n];
          for (var f = 0; f < input.files.length; f++) {
            var file = input.files[f];
            var type = file.type || "application/octet-stream";
            var response = await fetch("/uploads/presign", {
              method: "POST",
              headers: { "Content-Type": "application/json", "X-CSRF-Token": token },
              body: JSON.stringify({ kind: input.dataset.kind, filename: file.name, content_type: type })
            });
            var info = await response.json();
            if (!response.ok) throw new Error(file.name + ": " + (info.error || "upload could not start"));
            if (!info.direct) { direct = false; break; }
            direct = true;
            await put(info.url, file, info.content_type, function (pct) {
              if (status) status.textContent = "Uploading " + file.name + "… " + pct + "%";
            });
            hidden(form, input.name + "_key", info.key);
            hidden(form, input.name + "_name", file.name);
            hidden(form, input.name + "_type", type);
          }
          if (direct) input.removeAttribute("name");
        }
        if (status) status.textContent = direct ? "Saving…" : "Uploading…";
        form.dataset.ready = "1";
        form.submit();
      } catch (err) {
        if (status) status.textContent = err.message;
        if (button) button.disabled = false;
      }
    });
  });
})();
