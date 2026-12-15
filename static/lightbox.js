// Открывает фото из галереи на весь экран; закрытие — клик или Esc
document.addEventListener('click', function (e) {
  var img = e.target.closest('.gallery img');
  var box = document.querySelector('.lightbox');
  if (box) { box.remove(); return; }
  if (!img) return;
  box = document.createElement('div');
  box.className = 'lightbox';
  var big = document.createElement('img');
  big.src = img.dataset.full || img.src;
  big.alt = img.alt;
  box.appendChild(big);
  document.body.appendChild(box);
});
document.addEventListener('keydown', function (e) {
  if (e.key === 'Escape') { var b = document.querySelector('.lightbox'); if (b) b.remove(); }
});
