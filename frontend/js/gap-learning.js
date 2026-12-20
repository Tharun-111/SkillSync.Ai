/* This local planner uses the reviewed requirements, not job-board or profile data. */
const gapLearning = (() => {
  const tracks = [
    {skill:'Python', aliases:['python 3','python3'], source:'The Python Tutorial', url:'https://docs.python.org/3/tutorial/',
      access:'Free official tutorial', learn:'Study collections, functions, file I/O and exceptions.',
      build:'Summarize a fictional sales CSV by department; verify totals and skip malformed rows.',
      quiz:[
        ['What is the best standard collection for counting items by category?', ['A dictionary keyed by category','An integer','A tuple of booleans'], 0, 'A dictionary maps each category to its count.'],
        ['How should a script handle an input conversion that may raise ValueError?', ['Hide every exception','Remove validation','Catch ValueError near the conversion'], 2, 'Catch the expected exception and handle or report the bad row explicitly.']
      ]},
    {skill:'SQL', aliases:['structured query language'], source:'PostgreSQL SQL tutorial', url:'https://www.postgresql.org/docs/current/tutorial-sql.html',
      gradedPractice:{title:'Harvard CS50 SQL: Relating',url:'https://cs50.harvard.edu/sql/psets/1/'},
      access:'Free official tutorial', learn:'Practice SELECT, joins, grouping, and aggregate filters.',
      build:'Write a query that ranks departments by fulfilled orders while retaining departments with zero orders.',
      quiz:[
        ['Which join retains departments with no matching order?', ['LEFT JOIN from departments','INNER JOIN','CROSS JOIN'], 0, 'LEFT JOIN retains every row from the departments table.'],
        ['Which clause filters groups after aggregation?', ['WHERE','HAVING','ORDER BY'], 1, 'HAVING filters grouped results; WHERE filters rows before grouping.']
      ]},
    {skill:'Git', aliases:['git version control'], source:'Pro Git', url:'https://git-scm.com/book/en/v2',
      access:'Free book · CC BY-NC-SA 3.0', learn:'Learn commits, branches, merges and how to read diffs.',
      build:'Create a practice repo, merge a branch with a deliberate conflict, and explain your resolution.',
      quiz:[
        ['Which command shows the changes staged for the next commit?', ['git log','git diff --staged','git branch'], 1, 'The staged diff compares the index with the previous commit.'],
        ['What should you do after editing files to resolve a merge conflict?', ['Mark the resolved files with git add and finish the merge','Delete both branches','Push without committing'], 0, 'Staging the resolved files marks them ready for the merge commit.']
      ]},
    {skill:'React', aliases:['react.js','reactjs'], source:'Learn React', url:'https://react.dev/learn',
      access:'Free official tutorial', learn:'Work through components, lists, event handlers and state.',
      build:'Build a filterable list of fictional openings with an empty state and accessible controls.',
      quiz:[
        ['Which value should serve as a React key for a reorderable list?', ['A random value on each render','A stable ID for each item','The current list length'], 1, 'A stable ID preserves component identity when the list changes.'],
        ['Which hook commonly stores a component’s search input value?', ['useState','useRef only','useId'], 0, 'useState stores UI state and schedules a render when it changes.']
      ]},
    {skill:'FastAPI', aliases:['fast api'], source:'FastAPI Tutorial', url:'https://fastapi.tiangolo.com/tutorial/',
      access:'Free official tutorial', learn:'Study path parameters, request models and response validation.',
      build:'Build a fictional inventory API with tested success, invalid input and not-found cases.',
      quiz:[
        ['Which status does FastAPI normally return for a request body that fails validation?', ['201','200','422'], 2, 'Invalid request data normally yields a 422 validation response.'],
        ['What does a response model help control?', ['The validated fields returned to clients','The database server address','The TLS certificate lifetime'], 0, 'A response model validates and filters the output shape.']
      ]},
    {skill:'Docker', aliases:['docker containers'], source:'Get started with Docker containers', url:'https://docs.docker.com/learn/paths/get-started-with-docker-containers/',
      access:'Free official learning path', learn:'Learn images, containers, port mappings and persistent volumes.',
      build:'Containerize a toy service and demonstrate that a named volume preserves a fictional record.',
      quiz:[
        ['Which Docker object keeps application data after its container is removed?', ['A named volume','The container write layer','A mapped port'], 0, 'A named volume has a lifecycle independent of the container.'],
        ['Which file describes how Docker builds an image?', ['The application log','A Dockerfile','A shell history file'], 1, 'A Dockerfile declares instructions for building an image.']
      ]},
    {skill:'Machine Learning', aliases:['ml','scikit-learn','sklearn'], source:'Inria scikit-learn MOOC', url:'https://inria.github.io/scikit-learn-mooc/',
      access:'Free open course materials', learn:'Study held-out evaluation, model baselines, pipelines and leakage.',
      build:'Compare a baseline and a classifier on a public practice dataset and explain the test metric.',
      quiz:[
        ['When should you fit a scaler for a held-out evaluation?', ['Before splitting on all rows','Fit on training rows only','Fit independently on test rows'], 1, 'Fit preprocessing using only training data to avoid leakage, then transform unseen data.'],
        ['Which comparison shows whether a model improves on a trivial reference?', ['Training accuracy alone','The number of features','Held-out results against a baseline'], 2, 'Use the same held-out data and metric for the model and baseline.']
      ]}
  ];
  const norm = value => String(value ?? '').normalize('NFKC').trim().toLowerCase();
  function roadmap(missing) {
    const labels = new Map((Array.isArray(missing) ? missing : []).slice(0,30).map(label => [norm(label),label]));
    const known = [];
    for (const track of tracks) {
      const keys = [norm(track.skill), ...track.aliases].filter(key => labels.has(key));
      if (!keys.length) continue;
      known.push(track);
      keys.forEach(key => labels.delete(key));
    }
    return {known, unsupported:[...labels.values()]};
  }
  function suggestFromPosting(text) {
    const posting = norm(text).slice(0,12000);
    return tracks.filter(track => [norm(track.skill), ...track.aliases].some(term => {
      const escaped = term.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
      return new RegExp('(?:^|[^a-z0-9_])'+escaped+'(?=$|[^a-z0-9_])','i').test(posting);
    })).map(track=>track.skill);
  }
  function render(document, missing) {
    const {known,unsupported} = roadmap(missing);
    const section = document.createElement('section');
    function add(parent,tag,value='') {
      const node=document.createElement(tag); node.textContent=value; parent.append(node); return node;
    }
    add(section,'h3','Skill gap roadmap');
    add(section,'p','Based on the skills you entered from this posting. Follow the steps for each gap: Learn → Practice → Check.');
    if (!known.length && !unsupported.length) add(section,'p','No gaps found in the skills you listed. This does not establish employer eligibility.');
    if (unsupported.length) add(section,'p','No curated resource yet: '+unsupported.join(', ')+'. Check the posting for the exact skill or tool.');
    if (!known.length) return section;
    add(section,'p','Practice skill checks are not employer exams or certifications. Scores stay on this page and never change your verified skills.');
    const list=add(section,'ol');
    for (const track of known) {
      const item=add(list,'li');
      add(item,'h4',track.skill);
      const link=add(add(item,'p','Learn: '),'a',track.source);
      link.href=track.url;link.target='_blank';link.rel='noopener noreferrer';
      link.parentNode.append(document.createTextNode(' ('+track.access+'). '+track.learn));
      add(item,'p','Practice: '+track.build);
      if (track.gradedPractice) {
        const practice=add(item,'p','Optional external graded practice: ');
        const external=add(practice,'a',track.gradedPractice.title);
        external.href=track.gradedPractice.url;external.target='_blank';external.rel='noopener noreferrer';
        practice.append(document.createTextNode(' (free open courseware). CS50 handles grading; results do not sync to SkillSync.'));
      }
      const exercise=add(item,'details');
      add(exercise,'summary','Take the '+track.skill+' practice check');
      const fields=track.quiz.map(([question,choices])=>{
        const field=add(exercise,'label',question);
        const select=add(field,'select');
        add(select,'option','Choose an answer').value='';
        choices.forEach((choice,i)=>{add(select,'option',choice).value=String(i)});
        return select;
      });
      const grade=add(exercise,'button','Check answers');grade.type='button';grade.className='btn ghost';
      const score=add(exercise,'p');score.setAttribute('role','status');
      const feedback=add(exercise,'ol');
      function reset() {score.textContent='';feedback.textContent=''}
      for (const field of fields) field.addEventListener('change',reset);
      grade.addEventListener('click',()=>{
        reset();
        if (fields.some(field=>field.value==='')) {score.textContent='Answer every question before checking.';return}
        let points=0;
        track.quiz.forEach((entry,i)=>{
          const correct=Number(fields[i].value)===entry[2];
          points+=Number(correct);
          add(feedback,'li',(correct?'Correct. ':'Review this. ')+entry[3]);
        });
        score.textContent=points+' / '+track.quiz.length+' correct.';
      });
    }
    return section;
  }
  return {roadmap,render,suggestFromPosting};
})();
if (typeof module !== 'undefined') module.exports=gapLearning;
