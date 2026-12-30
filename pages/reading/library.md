---
layout: page
title: Library
permalink: /library/
tags: library read_list
update_date: 2026-05-02
---

<div class="post-header mb2">
  <span class="post-meta">Last updated: {{ page.update_date | date: site.date_format }}</span><br />
</div>

Selected books that I've read for enjoyment or learning. I also wrote [a post]({{ site.baseurl }}/read) about how I read.

To see things I haven't yet read browse the [/anti-library]({{ site.baseurl }}/anti-library/). All my (crappy) book reviews are at [/reviews]({{ site.baseurl }}/reviews/).

<div id="book-sort">
  <button id="sort-rating" aria-pressed="false">Sort by <strong>Rating</strong></button>
  <button id="sort-date" aria-pressed="true">Sort by <strong>Date</strong></button>
</div>

{% include bookshelf.html books=site.data.library limit=150 read=true %}

<script type="module">
  const shelf = document.getElementById('library-section');
  const byDate = Array.from(shelf.children);
  const byRating = [...byDate].sort((a, b) => b.dataset.rating - a.dataset.rating);
  const rating = document.getElementById('sort-rating');
  const date = document.getElementById('sort-date');

  function sortBooks(order) {
    shelf.replaceChildren(...order);
    rating.setAttribute('aria-pressed', order === byRating);
    date.setAttribute('aria-pressed', order === byDate);
  }
  rating.onclick = () => sortBooks(byRating);
  date.onclick = () => sortBooks(byDate);
</script>
