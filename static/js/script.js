
  function toggleDescription(id, event) {
    const desc = document.getElementById(`desc-${id}`);
    const btn = event.target;
    const isShort = desc.classList.contains("short");

    if (isShort) {
      desc.classList.remove("short");
      btn.textContent = "Read Less";
    } else {
      desc.classList.add("short");
      btn.textContent = "Read More";
    }
  }
