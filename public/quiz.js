// Practice questions: tap an option to check it. Without JS the "Show answer"
// <details> still works, so every answer and explanation is in the HTML.
(function () {
  var qs = document.querySelectorAll('.q[data-answer]');
  var total = qs.length, answered = 0, right = 0;
  var scoreEl = document.querySelector('.score');
  function showScore() {
    if (scoreEl) scoreEl.textContent = answered ? right + ' / ' + answered + ' correct' : total + ' questions';
  }
  qs.forEach(function (q) {
    var ans = parseInt(q.getAttribute('data-answer'), 10);
    var buttons = q.querySelectorAll('.opts button');
    var why = q.querySelector('.why');
    var verdict = q.querySelector('.verdict');
    buttons.forEach(function (b, i) {
      b.addEventListener('click', function () {
        buttons.forEach(function (x, j) {
          x.disabled = true;
          if (j === ans) x.classList.add('right');
        });
        answered++;
        if (i === ans) { right++; } else { b.classList.add('wrong'); }
        if (verdict) {
          verdict.textContent = i === ans ? 'Correct. ' : 'Not quite. ';
          verdict.className = 'verdict ' + (i === ans ? 'ok' : 'no');
        }
        if (why) why.open = true;
        showScore();
      });
    });
  });
  showScore();
})();
