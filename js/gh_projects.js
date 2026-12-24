const projects = document.getElementById("display-projects");
const template = document.getElementById("repo");
const username = projects.dataset.username;
const excluded = new Set([
  "library-management-slack-bot", "bazel-build_python_zip-bug-reproduction",
  "dotfiles", "homebrew-formulae", "ghportfolio", "golang-reactjs-skeleton-app",
  "bazel-python-mypy-protobuf", "arXie-Bot", username, username + ".github.com",
  username + ".github.io",
]);
const colors = {
  C: "#555555", "C++": "#f34b7d", CSS: "#563d7c", Go: "#375eab", HTML: "#e44b23",
  Java: "#b07219", JavaScript: "#f1e05a", "Jupyter Notebook": "#da5b0b",
  Python: "#3572a5", Ruby: "#701516", Rust: "#dea584", Scala: "#c22d40",
  Shell: "#89e051", TypeScript: "#2b7489",
};

function renderRepo(repo) {
  const card = template.content.cloneNode(true);
  const name = card.querySelector(".name");
  const lang = card.querySelector(".lang");
  const description = card.querySelector("p");
  const homepage = /^https?:\/\//i.test(repo.homepage) && repo.homepage;

  name.textContent = repo.name;
  name.href = homepage || repo.html_url;
  lang.style.backgroundColor = colors[repo.language] || "gray";
  lang.title = repo.language || "";
  card.querySelector(".stars").textContent = repo.stargazers_count;
  card.querySelector(".forks").textContent = repo.forks_count;
  for (const link of card.querySelectorAll(".numbertag")) link.href = repo.html_url;

  description.textContent = repo.description || "";
  if (homepage) {
    const link = document.createElement("a");
    link.href = link.textContent = homepage;
    description.append(" ", link);
  }
  return card;
}

try {
  const response = await fetch(`https://api.github.com/users/${username}/repos?per_page=100`);
  if (!response.ok) throw new Error(response.statusText);
  const repos = await response.json();
  projects.replaceChildren(...repos
    .filter(repo => !repo.fork && !excluded.has(repo.name))
    .sort((a, b) => b.forks_count - a.forks_count)
    .map(renderRepo));
} catch {
  projects.firstElementChild.remove();
  projects.lastElementChild.hidden = false;
}
