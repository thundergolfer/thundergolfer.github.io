---
layout: post
title: Computers are fast
date: 2024-07-4
summary: Do you know how much your computer can do in one second?
categories: performance programming modal
permalink: computers-are-fast
tags: popular
minutes: 1
---

Let's find out how well you know computers!

All of these programs have a variable **`N`** in them. Your mission: guess how big **`N`** must get before the program takes 1 second to run.

You don't need to guess exactly. Just try to guess the right order of magnitude!
The options are all between one (10^0) and ten billion (10^10).

### But first, some introductory points

- If the answer is 38,400, both 10,000 and 100,000 are considered correct answers.
  The goal is to not be wrong by more than 10x, one order of magnitude 🤓.
- We know computers have different disk & network & CPU speeds! We're trying to understand the difference between code that can run ten times a second (10 Hz) and 100,000 times a second (100 KHz). A newer computer won't make any of the benchmark code run 1000x faster.
  - That said, the results are from running on an 2023 Mac M2 Max with Python 3.11.7 and rustc 1.78.0 (9b00956e5 2024-04-29).
- The Rust code was compiled with `--release`, of course.

Good luck! The first time I tried [**the original quiz**](https://computers-are-fast.github.io/) (2014) I did decently but got a handful wrong. Each surprise is an invitation to question assumptions, and learn something new!

<div class="quiz-container">
  <div id="language-selector">
    <button class="toggle-button" value="rust">Rust</button>
    <button class="toggle-button" value="python">Python</button>
  </div>
  <div class="score-container" id="score-container" role="status">
    <strong>Score:</strong> <span id="score"></span><br>
    <strong>Unanswered:</strong> <span id="unanswered"></span>
  </div>
  <div id="quiz"></div>
  {% for benchmark in site.data.benchmarks %}
    {% assign language = benchmark[0] %}
    <template id="{{ language }}-questions">
      {% for question in benchmark[1].questions %}
        <div class="question" data-answer="{{ question.answer }}" data-exact="{{ question.estimated_n }}">
          <h3>{{ question.name }}</h3>
          <p>{{ question.bench_doc | escape }}</p>
          {% if question.hints.size > 0 %}
            <details>
              <summary>Hints</summary>
              <ul>{% for hint in question.hints %}<li>{{ hint | escape }}</li>{% endfor %}</ul>
            </details>
          {% endif %}
          {% if language == 'python' %}
            {% highlight python %}{{ question.bench_source }}{% endhighlight %}
          {% else %}
            {% highlight rust %}{{ question.bench_source }}{% endhighlight %}
          {% endif %}
          <div class="options"></div>
          <p class="exact-answer" hidden><strong>Answer:</strong> <span></span></p>
        </div>
      {% endfor %}
    </template>
  {% endfor %}
</div>

<script type="module">
  const quiz = document.getElementById('quiz');
  const selector = document.querySelectorAll('#language-selector button');
  const counter = document.getElementById('score-container');
  let score, answered;

  function updateScore() {
    const remaining = quiz.children.length - answered;
    document.getElementById('score').textContent = score + '/' + answered;
    document.getElementById('unanswered').textContent = remaining;
    const green = answered ? Math.floor(200 * score / answered) : 0;
    counter.style.color = answered ? `rgb(${200 - green}, ${green}, 50)` : '';
    if (remaining === 0 && score === answered) celebrate();
  }

  function start(language) {
    quiz.dataset.language = language;
    for (const button of selector) {
      button.setAttribute('aria-pressed', button.value === language);
    }
    const questions = document.getElementById(language + '-questions').content.cloneNode(true);
    for (const options of questions.querySelectorAll('.options')) {
      for (let n = 1; n <= 1e10; n *= 10) {
        const button = document.createElement('button');
        button.value = n;
        button.textContent = n.toLocaleString('en-GB');
        options.append(button);
      }
    }
    quiz.replaceChildren(questions);
    score = answered = 0;
    updateScore();
  }

  quiz.addEventListener('click', event => {
    const guess = event.target.closest('.options button');
    if (!guess || guess.disabled) return;
    const question = guess.closest('.question');
    const answer = Number(question.dataset.answer);
    const exact = Number(question.dataset.exact);
    /* Accept the two powers of ten bracketing the measurement. */
    const adjacent = answer * 10 ** Math.sign(exact - answer);
    for (const button of guess.parentElement.children) {
      button.disabled = true;
      const n = Number(button.value);
      if (n === answer || n === adjacent) button.classList.add('correct');
    }
    if (guess.classList.contains('correct')) score++;
    else guess.classList.add('wrong');
    answered++;
    const result = question.querySelector('.exact-answer');
    result.querySelector('span').textContent = exact.toLocaleString('en-GB');
    result.hidden = false;
    updateScore();
  });

  function celebrate() {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const colors = quiz.dataset.language === 'python'
      ? ['#ffde57', '#4584b6'] : ['#b7410e', '#0eb7a1', '#0a8071', '#b77f0e'];
    for (let i = 0; i < 100; i++) {
      const piece = document.createElement('span');
      piece.className = 'confetti';
      piece.style.background = colors[i % colors.length];
      document.body.append(piece);
      const x = Math.random() * 100 - 50;
      piece.animate([
        { transform: 'translate(0, 0)' },
        { transform: `translate(${x / 2}vw, ${-Math.random() * 55}vh) rotate(180deg)` },
        { transform: `translate(${x}vw, 45vh) rotate(540deg)`, opacity: 0 }
      ], 1000 + Math.random() * 1000).onfinish = () => piece.remove();
    }
  }

  for (const button of selector) button.onclick = () => start(button.value);
  start('python');
</script>

<div class="callout-panel callout-panel-info">
    <span class="callout-panel-icon callout-panel-info-icon">
        <span class="" role="img" aria-label="Panel info">
            <svg width="24" height="24" viewBox="0 0 24 24" focusable="false" role="presentation">
                <path d="M12 20a8 8 0 1 1 0-16 8 8 0 0 1 0 16zm0-8.5a1 1 0 0 0-1 1V15a1 1 0 0 0 2 0v-2.5a1 1 0 0 0-1-1zm0-1.125a1.375 1.375 0 1 0 0-2.75 1.375 1.375 0 0 0 0 2.75z" fill="currentColor" fill-rule="evenodd"></path>
            </svg>
        </span>
    </span>
    <div class="ak-editor-panel__content">
        <p data-renderer-start-pos="97">
            The code for these benchmarks is at <a href="https://github.com/thundergolfer/uni/tree/main/performance/computers-are-fast">github.com/thundergolfer/uni/tree/main/performance/computers-are-fast</a>
        </p>
        <br>
        <p>
            If you want to improve your performance estimation skills I'd recommend checking out <a href="https://teachyourselfcs.com/">teachyourselfcs.com</a> and <a href="https://github.com/sirupsen/napkin-math">sirupsen/napkin-math</a>.
        </p>
    </div>
</div>

<style>
    #quiz figure { margin-inline: 0; }
    #quiz pre { tab-size: 4; background: #011627; }
    #quiz pre code, #quiz .highlight span { color: #d6deeb; }
    #quiz .highlight :is(.k, .kd, .kn, .o) { color: #c792ea; }
    #quiz .highlight :is(.nf, .nb, .nc) { color: #82aaff; }
    #quiz .highlight :is(.s, .s1, .s2) { color: #ecc48d; }
    #quiz .highlight .mi { color: #f78c6c; }
    #quiz .highlight :is(.c, .c1) { color: #7fdbca; }
    #quiz summary { cursor: pointer; }
    .confetti {
        position: fixed;
        top: 60%;
        left: 50%;
        width: 6px;
        height: 12px;
        pointer-events: none;
        z-index: 10;
    }

    .quiz-container {
        margin: 0 auto;
        font-family: Arial, sans-serif;
    }
    .question {
        margin-bottom: 20px;
        padding: 10px;
        border: 1px solid #ddd;
        border-radius: 5px;
    }
    .options button {
        margin: 5px;
        padding: 10px;
        font-size: 16px;
        cursor: pointer;
        border-style: solid;
        border-width: 1px;
        border-radius: 0.25em;
        border-color: hsla(0, 0%, 0%, .2);
    }
    .correct {
        background-color: green;
        color: white;
    }
    .wrong {
        background-color: red;
        color: white;
    }
    .score-container {
        position: fixed;
        right: 5em;
        top: 50%;
        transform: translateY(-50%);
        padding: 20px;
        background: #f8f8f8;
        border: 1px solid #ddd;
        border-radius: 5px;
        box-shadow: 0 0 10px rgba(0,0,0,0.1);
        font-size: 18px;
    }
    .exact-answer {
        margin-top: 10px;
        color: #333;
    }
    #language-selector {
        display: flex;
        justify-content: space-between;
        margin-bottom: 0.5em;
    }
    .toggle-button {
        display: inline-block;
        padding: 10px 20px;
        border: 2px solid #ccc;
        border-radius: 5px;
        cursor: pointer;
        user-select: none;
        font-weight: bold;
        width: 49%;
    }
    .toggle-button[aria-pressed=true] {
        background-color: #2323ff;
        color: white;
        border-color: #2323ff;
    }
    @media screen and (max-width: 1268px) {
        #score-container {
            display: none;
        }
    }
</style>

<style>
.callout-panel {
    border-radius: 3px;
    margin: 1.2rem 0px 1.2rem 0px;
    padding: 20px;
    min-width: 48px;
    display: flex;
    /*-webkit-box-align: baseline;*/
    /*align-items: baseline;*/
    word-break: break-word;
    border: none;
}

.callout-panel p {
    margin-bottom: 0;
    line-height: 24px;
}

.callout-panel-icon {
    display: block;
    flex-shrink: 0;
    height: 24px;
    width: 24px;
    box-sizing: content-box;
    padding-right: 8px;
    color: rgb(0, 82, 204);
}


.callout-panel-info {
    background-color: rgb(250, 250, 255);
}

.callout-panel-info-icon {
    color: blue;
}

.callout-panel-warning {
    background-color: rgb(255, 250, 200);
}

.callout-panel-warning-icon {
    color: orange;
}

</style>
