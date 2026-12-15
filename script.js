const SITE_AUTHOR = 'Christos Balaktsis';

document.getElementById('year').textContent = new Date().getFullYear();
loadPublications();

/**
 * Render publications.json, which the fetch-publications workflow keeps updated.
 */
async function loadPublications() {
  const container = document.querySelector('.publications-list');

  try {
    const response = await fetch('publications.json');
    if (!response.ok) {
      throw new Error(`publications.json: HTTP ${response.status}`);
    }
    const { publications } = await response.json();

    // Newest first, then by title
    publications.sort((a, b) => b.year - a.year || a.title.localeCompare(b.title));

    const years = [...new Set(publications.map(pub => pub.year))];
    container.replaceChildren(...years.map(year =>
      renderYear(year, publications.filter(pub => pub.year === year))
    ));
  } catch (error) {
    console.error('Error loading publications:', error);
    container.querySelector('.publications-status').textContent =
      'Publications could not be loaded. Please see the Google Scholar profile linked above.';
  }
}

function renderYear(year, publications) {
  const group = element('div', 'publication-year');
  const list = element('ul');
  list.append(...publications.map(renderPublication));
  group.append(element('h3', '', year || 'Undated'), list);
  return group;
}

function renderPublication(pub) {
  const item = element('li', 'publication');

  const title = element('p', 'publication-title');
  const link = element('a', '', pub.title);
  link.href = pub.link;
  link.target = '_blank';
  link.rel = 'noopener';
  title.append(link);

  const authors = element('p', 'publication-authors');
  pub.authors.split(', ').forEach((name, index) => {
    if (index > 0) authors.append(', ');
    authors.append(name === SITE_AUTHOR ? element('strong', '', name) : name);
  });

  item.append(title, authors);
  if (pub.venue) item.append(element('p', 'publication-venue', pub.venue));
  return item;
}

function element(tag, className = '', text = '') {
  const el = document.createElement(tag);
  if (className) el.className = className;
  el.textContent = text;
  return el;
}
