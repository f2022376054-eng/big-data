(function () {
  "use strict";

  var PALETTE = ["#2a78d6", "#c2418f", "#1f9e89", "#f0a73a", "#4c5fd5", "#e34948", "#8a6bd1", "#5aa43c", "#8a8984"];
  var SENT_COLORS = { Positive: "#2a78d6", Neutral: "#a9a8a3", Negative: "#e34948" };
  var app = document.getElementById("app");
  var charts = [];
  var cache = {};
  var S = null;

  Chart.defaults.font.family = "Inter, Segoe UI, system-ui, sans-serif";
  Chart.defaults.color = "#52514e";
  Chart.defaults.plugins.legend.labels.boxWidth = 12;

  function load(name) {
    if (!cache[name]) {
      cache[name] = fetch("data/" + name + ".json").then(function (r) {
        if (!r.ok) throw new Error("Could not load data/" + name + ".json");
        return r.json();
      });
    }
    return cache[name];
  }

  function table(name) {
    return load(name).then(function (d) {
      return d.rows.map(function (row) {
        var o = {};
        d.columns.forEach(function (c, i) { o[c] = row[i]; });
        return o;
      });
    });
  }

  function esc(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function num(v, d) {
    if (v == null || v === "" || isNaN(v)) return "-";
    return Number(v).toLocaleString("en-US", { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 });
  }
  function pct(v, d) {
    if (v == null || isNaN(v)) return "-";
    return (Number(v) * 100).toFixed(d || 0) + "%";
  }
  function sentTag(s) {
    return '<span class="tag ' + (s === "Positive" ? "ok" : s === "Negative" ? "warn" : "mid") + '">' + esc(s) + "</span>";
  }
  function head(title, text) {
    return '<header class="page-head"><h1>' + title + "</h1><p>" + text + "</p></header>";
  }
  function card(title, sub, body, extra) {
    return '<div class="card"' + (extra || "") + "><h2>" + title + "</h2>" + (sub ? '<p class="sub">' + sub + "</p>" : "") + body + "</div>";
  }
  function stat(v, l) {
    return '<div class="card stat"><div class="v">' + v + '</div><div class="l">' + esc(l) + "</div></div>";
  }
  function canvas(id, h) {
    return '<canvas id="' + id + '"' + (h ? ' style="max-height:' + h + 'px"' : "") + "></canvas>";
  }
  function chart(id, config) {
    var el = document.getElementById(id);
    if (el) charts.push(new Chart(el, config));
  }
  function hbar(id, obj) {
    chart(id, {
      type: "bar",
      data: { labels: Object.keys(obj), datasets: [{ data: Object.values(obj).map(function (v) { return +(v * 100).toFixed(1); }), backgroundColor: "#2a78d6", borderRadius: 4 }] },
      options: { indexAxis: "y", plugins: { legend: { display: false } }, scales: { x: { ticks: { callback: function (v) { return v + "%"; } } } } }
    });
  }
  function donut(id, obj, colors) {
    chart(id, {
      type: "doughnut",
      data: { labels: Object.keys(obj), datasets: [{ data: Object.values(obj), backgroundColor: colors || PALETTE }] },
      options: { plugins: { legend: { position: "bottom" } }, cutout: "60%" }
    });
  }

  var pages = {};

  pages.overview = function () {
    var o = S.overview, e = S.evaluation;
    app.innerHTML = head("Audience &amp; Campaign Intelligence",
      "Instagram, TikTok and Facebook posts for women's lawn suits from five anonymised brands, plus the comments collected on them. The engine groups similar audience behaviour, flags unusual posts and turns the findings into marketing actions.") +
      '<div class="grid g4">' + stat(num(o.posts), "posts") + stat(num(o.comments), "comments analysed") +
      stat(num(o.commenters), "unique commenters") + stat(S.q3.count, "unusual posts flagged") + "</div>" +
      '<div class="grid g3">' +
      card("Comment language", "Code-mixed: English, Roman Urdu and Urdu script", canvas("lang")) +
      card("Comment sentiment", "VADER from Project 1 + Roman Urdu lexicon", canvas("sent")) +
      card("Purchase intent", "Rule-based intent level per comment", canvas("intent")) + "</div>" +
      '<div class="grid g2">' +
      card("What comments are about", "Share of all comments by discovered topic", canvas("topics")) +
      card("Model quality", "Checked against the generator's own labels, which the engine never sees",
        "<table>" +
        "<tr><td>Comment topic accuracy</td><td class=\"n\">" + pct(e.topic_accuracy, 1) + "</td></tr>" +
        "<tr><td>Topic agreement (adjusted Rand index)</td><td class=\"n\">" + e.topic_adjusted_rand + "</td></tr>" +
        "<tr><td>Language detection accuracy</td><td class=\"n\">" + pct(e.language_accuracy, 1) + "</td></tr>" +
        "<tr><td>Audience segment agreement (adjusted Rand index)</td><td class=\"n\">" + e.segment_adjusted_rand + "</td></tr>" +
        "<tr><td>Unusual-post precision</td><td class=\"n\">" + pct(e.anomaly_precision, 1) + "</td></tr>" +
        "<tr><td>Unusual-post recall</td><td class=\"n\">" + pct(e.anomaly_recall, 1) + "</td></tr></table>" +
        '<p class="sub" style="margin-top:12px">Data collected ' + esc(o.collection_date) + " · source: " + esc(o.source) + " · category: " + esc(o.product_category) + "</p>") +
      "</div>";
    donut("lang", o.languages);
    donut("sent", o.sentiment, Object.keys(o.sentiment).map(function (k) { return SENT_COLORS[k]; }));
    donut("intent", o.purchase_intent);
    hbar("topics", S.q2.need_share);
  };

  pages.content = function () {
    var q = S.q1;
    var rows = q.by_type.map(function (r) {
      return "<tr><td>" + esc(r.content_type) + '</td><td class="n">' + r.posts + '</td><td class="n">' + num(r.avg_likes) +
        '</td><td class="n">' + num(r.avg_comments) + '</td><td class="n">' + num(r.avg_shares) + '</td><td class="n">' + num(r.avg_views) +
        '</td><td class="n"><strong>' + num(r.engagement_index, 2) + '</strong></td><td class="n">' + pct(r.high_intent_share, 1) +
        '</td><td class="n">' + num(r.avg_sentiment, 3) + "</td></tr>";
    }).join("");
    var groups = q.groups.map(function (r) {
      return "<tr><td><strong>" + esc(r.content_group) + '</strong></td><td class="n">' + r.posts + "</td><td>" + esc(r.top_content_type) +
        '</td><td class="n">' + num(r.engagement_index, 2) + '</td><td class="n">' + num(r.comment_ratio, 3) + '</td><td class="n">' +
        pct(r.high_intent_share, 1) + '</td><td class="n">' + pct(r.praise_share) + '</td><td class="n">' + pct(r.discount_share) +
        '</td><td class="n">' + pct(r.complaint_share, 1) + "</td></tr>";
    }).join("");
    var camps = q.by_campaign.map(function (r) {
      return "<tr><td>" + esc(r.campaign) + '</td><td class="n">' + r.posts + '</td><td class="n">' + num(r.engagement_index, 2) +
        '</td><td class="n">' + pct(r.discount_share, 1) + '</td><td class="n">' + pct(r.high_intent_share, 1) + "</td></tr>";
    }).join("");
    app.innerHTML = head("Q1 · Which content attracts attention?",
      "Engagement index = a post's likes + comments + shares divided by the median for the same brand on the same platform, so a small brand's good post is compared fairly with a large brand's. 1.0 means typical; 2.0 means twice the usual engagement.") +
      '<div class="grid g2">' + card("Median engagement index by content type", "All platforms", canvas("types")) +
      card("Content type × platform", "Median engagement index", canvas("matrix")) + "</div>" +
      card("Content type performance", "Shares are not public on Instagram, and views are only available for video content, so averages use the posts where they exist",
        '<table><tr><th>Content type</th><th class="n">Posts</th><th class="n">Avg likes</th><th class="n">Avg comments</th><th class="n">Avg shares</th><th class="n">Avg views</th><th class="n">Engagement index</th><th class="n">High-intent comments</th><th class="n">Avg sentiment</th></tr>' + rows + "</table>") +
      card("Content groups (K-Means)", "Posts clustered on engagement index, comments per like and what their comments ask for",
        '<table><tr><th>Group</th><th class="n">Posts</th><th>Most common format</th><th class="n">Engagement index</th><th class="n">Comments / like</th><th class="n">High intent</th><th class="n">Praise</th><th class="n">Discount</th><th class="n">Complaints</th></tr>' + groups + "</table>") +
      card("Campaigns", "", '<table><tr><th>Campaign</th><th class="n">Posts</th><th class="n">Engagement index</th><th class="n">Discount requests</th><th class="n">High-intent comments</th></tr>' + camps + "</table>");
    chart("types", {
      type: "bar",
      data: { labels: q.by_type.map(function (r) { return r.content_type; }), datasets: [{ data: q.by_type.map(function (r) { return r.engagement_index; }), backgroundColor: "#2a78d6", borderRadius: 4 }] },
      options: { plugins: { legend: { display: false } } }
    });
    var m = q.by_platform_type;
    var plats = Object.keys(m[0]).filter(function (k) { return k !== "content_type"; });
    chart("matrix", {
      type: "bar",
      data: { labels: m.map(function (r) { return r.content_type; }), datasets: plats.map(function (p, i) { return { label: p, data: m.map(function (r) { return r[p]; }), backgroundColor: PALETTE[i], borderRadius: 3 }; }) }
    });
  };

  pages.needs = function () {
    var q = S.q2;
    var clusters = q.clusters.map(function (r) {
      return '<tr><td><span class="tag">' + esc(r.topic) + '</span></td><td class="n">' + r.comments + '</td><td class="n">' + pct(r.topic_purity) +
        "</td><td>" + esc(r.examples) + "</td></tr>";
    }).join("");
    app.innerHTML = head("Q2 · What does the audience want?",
      "Comments are converted to character n-gram TF-IDF vectors, which copes with Roman Urdu spelling variation. Seeded K-Means groups them into " + q.model.topics +
      " need-based topics: " + pct(q.model.seed_share) + " of comments matched exactly one topic's keywords and were used only to place the starting centroids. A second, unsupervised K-Means pass (k = " +
      q.model.discovery_k + ", chosen by silhouette score) discovers finer sub-themes inside each topic.") +
      '<div class="grid g2">' + card("Share of comments by topic", "", canvas("share")) + card("Sentiment within each topic", "", canvas("sent")) + "</div>" +
      card("What each content type triggers", "Share of comments by topic, per content type", canvas("bytype", 380)) +
      card("Discovered sub-themes", "Unsupervised clusters with their dominant topic and example comments",
        '<table><tr><th>Topic</th><th class="n">Comments</th><th class="n">Purity</th><th>Example comments</th></tr>' + clusters + "</table>");
    hbar("share", q.need_share);
    var st = q.sentiment_by_topic;
    chart("sent", {
      type: "bar",
      data: { labels: st.map(function (r) { return r.topic; }), datasets: ["Positive", "Neutral", "Negative"].map(function (k) { return { label: k, data: st.map(function (r) { return +((r[k] || 0) * 100).toFixed(1); }), backgroundColor: SENT_COLORS[k] }; }) },
      options: { indexAxis: "y", scales: { x: { stacked: true, max: 100 }, y: { stacked: true } } }
    });
    var bt = q.topic_by_type;
    var topics = Object.keys(bt[0]).filter(function (k) { return k !== "content_type"; });
    chart("bytype", {
      type: "bar",
      data: { labels: bt.map(function (r) { return r.content_type; }), datasets: topics.map(function (t, i) { return { label: t, data: bt.map(function (r) { return +(r[t] * 100).toFixed(1); }), backgroundColor: PALETTE[i % PALETTE.length] }; }) },
      options: { scales: { x: { stacked: true }, y: { stacked: true, max: 100, ticks: { callback: function (v) { return v + "%"; } } } } }
    });
  };

  pages.anomalies = function () {
    var q = S.q3;
    var stats = Object.keys(q.by_type).map(function (k) { return stat(q.by_type[k], k); }).join("");
    var rows = q.posts.map(function (r) {
      var cls = (r.anomaly_type === "Complaint surge" || r.anomaly_type === "Under-performer") ? "warn" : r.anomaly_type === "Breakout post" ? "ok" : "mid";
      return '<tr><td><a href="#/post/' + esc(r.post_id) + '">' + esc(r.post_id) + '</a></td><td><span class="tag ' + cls + '">' + esc(r.anomaly_type) +
        "</span></td><td>" + esc(r.brand) + "</td><td>" + esc(r.platform) + "</td><td>" + esc(r.content_type) + '</td><td class="n">' + num(r.likes) +
        '</td><td class="n">' + num(r.comments_count) + '</td><td class="n">' + num(r.engagement_index, 2) + "</td><td>" + esc(r.anomaly_reason) + "</td></tr>";
    }).join("");
    app.innerHTML = head("Q3 · Which marketing patterns are unusual?",
      "Each post is compared with posts of the same format on the same platform. Robust z-scores (median and MAD) flag engagement or comments-per-like far from the norm, a binomial test flags posts with significantly more complaints than the overall rate, and an Isolation Forest catches unusual combinations of these signals. Flagged posts are leads for investigation, not verdicts.") +
      '<div class="grid g4">' + stats + "</div>" +
      card("Engagement vs comments per like", "Every post (log scales); red points are flagged", canvas("scatter", 420)) +
      card("Flagged posts", "Sorted by Isolation Forest score; open a post to read its comments",
        '<table><tr><th>Post</th><th>Type</th><th>Brand</th><th>Platform</th><th>Format</th><th class="n">Likes</th><th class="n">Comments</th><th class="n">Eng. index</th><th>Why it was flagged</th></tr>' + rows + "</table>");
    function ds(flag, color, label) {
      return {
        label: label, backgroundColor: color, pointRadius: flag ? 4 : 2,
        data: q.scatter.filter(function (p) { return p.is_anomaly === flag; }).map(function (p) { return { x: p.engagement_index, y: p.comment_ratio, id: p.post_id }; })
      };
    }
    chart("scatter", {
      type: "scatter",
      data: { datasets: [ds(false, "rgba(42,120,214,.25)", "Normal"), ds(true, "#e34948", "Flagged")] },
      options: {
        scales: { x: { type: "logarithmic", title: { display: true, text: "Engagement index" } }, y: { type: "logarithmic", title: { display: true, text: "Comments per like" } } },
        plugins: { tooltip: { callbacks: { label: function (c) { return c.raw.id + ": index " + c.raw.x.toFixed(2) + ", " + c.raw.y.toFixed(3) + " comments/like"; } } } },
        onClick: function (evt, items) { if (items.length) { var p = evt.chart.data.datasets[items[0].datasetIndex].data[items[0].index]; location.hash = "#/post/" + p.id; } }
      }
    });
  };

  pages.segments = function () {
    var q = S.q4, labels = S.topic_labels;
    var rows = q.segments.map(function (r) {
      return "<tr><td><strong>" + esc(r.segment) + '</strong></td><td class="n">' + r.commenters + '</td><td class="n">' + pct(r.share_of_active) +
        "</td><td>" + esc(r.top_needs) + '</td><td class="n">' + num(r.comments) + '</td><td class="n">' + pct(r.high_intent_share, 1) +
        '</td><td class="n">' + num(r.avg_sentiment, 3) + "</td></tr>";
    }).join("");
    app.innerHTML = head("Q4 · Which audience needs should the brand address?",
      "Each of the " + num(q.model.active_commenters) + " commenters with at least three comments is described by the share of their comments in each topic. K-Means groups commenters with similar profiles; k = " +
      q.model.k + " was chosen by silhouette score. Each segment is named after the need that dominates its centroid.") +
      '<div class="grid g2">' + card("Segment size", "Share of active commenters", canvas("size")) +
      card("Segment profiles", "Average share of each segment's comments by topic", canvas("profile")) + "</div>" +
      card("Segments", "", '<table><tr><th>Segment</th><th class="n">Commenters</th><th class="n">Share</th><th>Top needs</th><th class="n">Comments</th><th class="n">High intent</th><th class="n">Avg sentiment</th></tr>' + rows + "</table>");
    chart("size", {
      type: "doughnut",
      data: { labels: q.segments.map(function (r) { return r.segment; }), datasets: [{ data: q.segments.map(function (r) { return r.commenters; }), backgroundColor: PALETTE }] },
      options: { plugins: { legend: { position: "right" } }, cutout: "55%" }
    });
    var keys = Object.keys(labels);
    chart("profile", {
      type: "bar",
      data: { labels: q.segments.map(function (r) { return r.segment; }), datasets: keys.map(function (k, i) { return { label: labels[k], data: q.segments.map(function (r) { return +((r["profile_" + k] || 0) * 100).toFixed(1); }), backgroundColor: PALETTE[i % PALETTE.length] }; }) },
      options: { indexAxis: "y", scales: { x: { stacked: true, max: 100, ticks: { callback: function (v) { return v + "%"; } } }, y: { stacked: true } }, plugins: { legend: { position: "bottom" } } }
    });
  };

  pages.recommendations = function () {
    var recs = S.q5.map(function (r) {
      var cls = r.area === "Customer service" ? "warn" : r.area === "Content" ? "ok" : "mid";
      return '<div class="rec"><div class="area"><span class="tag ' + cls + '">' + esc(r.area) + "</span></div><div><h3>" + esc(r.action) + "</h3><p>" + esc(r.evidence) + "</p></div></div>";
    }).join("");
    app.innerHTML = head("Q5 · What should the marketing team do next?",
      "Every recommendation is generated from the numbers on the previous pages, and each one shows the evidence behind it.") +
      '<div class="card">' + recs + "</div>";
  };

  function commentRow(c, post) {
    return "<tr>" + (post ? '<td><a href="#/post/' + esc(c.post_id) + '">' + esc(c.post_id) + "</a></td><td>" + esc(post.brand) + "</td>" : "") +
      '<td class="' + (c.language_type === "Urdu" ? "urdu" : "") + '">' + esc(c.comment_text) + "</td><td>" + esc(c.language_type) +
      '</td><td><span class="tag">' + esc(c.topic) + "</span></td><td>" + sentTag(c.sentiment) + '</td><td class="n">' + num(c.sentiment_score, 3) +
      "</td><td>" + esc(c.purchase_intent) + "</td></tr>";
  }

  var explorer = { q: "", topic: "", language_type: "", sentiment: "", purchase_intent: "", brand: "", page: 1 };

  pages.comments = function () {
    app.innerHTML = head("Comment explorer", "Table B with the fields the engine added: language type, topic, sentiment and purchase intent.") + '<div class="card"><p class="loading">Loading comments…</p></div>';
    Promise.all([table("comments"), table("posts")]).then(function (res) {
      var comments = res[0], postIndex = {};
      res[1].forEach(function (p) { postIndex[p.post_id] = p; });
      function uniq(key, fromPosts) {
        var set = {};
        (fromPosts ? res[1] : comments).forEach(function (r) { set[r[key]] = 1; });
        return Object.keys(set).sort();
      }
      var options = {
        topic: ["All topics", uniq("topic")], language_type: ["All languages", uniq("language_type")],
        sentiment: ["All sentiment", ["Positive", "Neutral", "Negative"]], purchase_intent: ["All intent levels", uniq("purchase_intent")],
        brand: ["All brands", uniq("brand", true)]
      };
      var selects = Object.keys(options).map(function (k) {
        return '<select data-key="' + k + '"><option value="">' + options[k][0] + "</option>" + options[k][1].map(function (v) {
          return '<option value="' + esc(v) + '"' + (explorer[k] === v ? " selected" : "") + ">" + esc(v) + "</option>";
        }).join("") + "</select>";
      }).join("");
      app.querySelector(".card").innerHTML = '<form class="filters" id="filters"><input type="search" id="q" placeholder="Search text" value="' + esc(explorer.q) + '">' + selects +
        '</form><p class="sub" id="count"></p><div id="rows"></div><div class="pager" id="pager"></div>';
      var perPage = 50;
      function render() {
        var q = explorer.q.toLowerCase();
        var rows = comments.filter(function (c) {
          var p = postIndex[c.post_id] || {};
          return (!explorer.topic || c.topic === explorer.topic) && (!explorer.language_type || c.language_type === explorer.language_type) &&
            (!explorer.sentiment || c.sentiment === explorer.sentiment) && (!explorer.purchase_intent || c.purchase_intent === explorer.purchase_intent) &&
            (!explorer.brand || p.brand === explorer.brand) && (!q || c.comment_text.toLowerCase().indexOf(q) !== -1);
        });
        var pages = Math.max(1, Math.ceil(rows.length / perPage));
        explorer.page = Math.min(explorer.page, pages);
        var slice = rows.slice((explorer.page - 1) * perPage, explorer.page * perPage);
        document.getElementById("count").textContent = num(rows.length) + " comments";
        document.getElementById("rows").innerHTML = '<table><tr><th>Post</th><th>Brand</th><th>Comment</th><th>Language</th><th>Topic</th><th>Sentiment</th><th class="n">Score</th><th>Purchase intent</th></tr>' +
          slice.map(function (c) { return commentRow(c, postIndex[c.post_id] || {}); }).join("") + "</table>";
        document.getElementById("pager").innerHTML = (explorer.page > 1 ? '<a href="#" data-step="-1">&larr; Previous</a>' : "") +
          "<span>Page " + explorer.page + " of " + pages + "</span>" + (explorer.page < pages ? '<a href="#" data-step="1">Next &rarr;</a>' : "");
      }
      document.getElementById("filters").addEventListener("change", function (e) {
        if (e.target.dataset.key) { explorer[e.target.dataset.key] = e.target.value; explorer.page = 1; render(); }
      });
      document.getElementById("filters").addEventListener("submit", function (e) { e.preventDefault(); });
      document.getElementById("q").addEventListener("input", function (e) { explorer.q = e.target.value; explorer.page = 1; render(); });
      document.getElementById("pager").addEventListener("click", function (e) {
        if (e.target.dataset.step) { e.preventDefault(); explorer.page += Number(e.target.dataset.step); render(); window.scrollTo(0, 0); }
      });
      render();
    });
  };

  pages.post = function (id) {
    app.innerHTML = '<p class="loading">Loading…</p>';
    Promise.all([table("posts"), table("comments")]).then(function (res) {
      var post = res[0].filter(function (p) { return p.post_id === id; })[0];
      if (!post) { app.innerHTML = head("Post not found", "No post with id " + esc(id) + "."); return; }
      var rows = res[1].filter(function (c) { return c.post_id === id; }).map(function (c) { return commentRow(c, null); }).join("");
      app.innerHTML = head(esc(post.post_id) + " · " + esc(post.brand) + " · " + esc(post.platform),
        esc(post.content_type) + " for the " + esc(post.campaign) + " campaign, posted " + post.days_since_post + " days before collection." +
        (post.anomaly_reason ? "<br><strong>Flagged:</strong> " + esc(post.anomaly_reason) : "")) +
        '<div class="grid g4">' + stat(num(post.likes), "likes") + stat(num(post.comments_count), "comments") + stat(num(post.shares), "shares") +
        stat(num(post.engagement_index, 2), "engagement index") + "</div>" +
        card("Collected comments", "", "<table><tr><th>Comment</th><th>Language</th><th>Topic</th><th>Sentiment</th><th class=\"n\">Score</th><th>Purchase intent</th></tr>" + rows + "</table>") +
        '<p><a href="#/anomalies">&larr; Back to unusual posts</a></p>';
    });
  };

  function route() {
    charts.forEach(function (c) { c.destroy(); });
    charts = [];
    var parts = (location.hash || "#/overview").replace(/^#\//, "").split("/");
    var name = pages[parts[0]] ? parts[0] : "overview";
    document.querySelectorAll("#nav a").forEach(function (a) {
      a.classList.toggle("active", a.dataset.page === (name === "post" ? "anomalies" : name));
    });
    var titles = { overview: "Overview", content: "Q1 Content", needs: "Q2 Audience needs", anomalies: "Q3 Unusual patterns", segments: "Q4 Audience segments", recommendations: "Q5 Recommendations", comments: "Comment explorer", post: "Post " + (parts[1] || "") };
    document.title = titles[name] + " · Audience Intelligence Engine";
    pages[name](decodeURIComponent(parts[1] || ""));
    window.scrollTo(0, 0);
  }

  load("summary").then(function (summary) {
    S = summary;
    window.addEventListener("hashchange", route);
    route();
  }).catch(function (err) {
    app.innerHTML = head("Data not found", esc(err.message) + ". Run <code>python engine.py</code> to generate the website data.");
  });
})();
