const $ = id => document.getElementById(id);
const REFRESH = 60_000;
let shown = "";
let asked = 0;
let jobsStarted = 0;
let searching = 0;

function make(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
}

function picture(address, className) {
    if (!/^https:\/\//.test(address)) return make("div", `${className} blank`);
    const image = make("img", className);
    image.src = address;
    image.alt = "";
    image.loading = "lazy";
    return image;
}

function link(address, text) {
    const a = make("a", "", text);
    if (/^https:\/\/([a-z]+\.)?twitch\.tv\//.test(address)) a.href = address;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    return a;
}

const number = n => n.toLocaleString();

function since(started) {
    const minutes = Math.max(0, Math.floor((Date.now() - new Date(started)) / 60_000));
    return minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

async function ask(path) {
    let reply;
    try {
        reply = await fetch(path, { signal: AbortSignal.timeout(30_000) });
    } catch {
        throw new Error("The app did not answer. Is it running?");
    }
    const data = await reply.json().catch(() => ({}));
    if (!reply.ok) throw new Error(data.error || "Something went wrong.");
    return data;
}

async function showLive() {
    const streams = await ask("/api/live");
    $("live").replaceChildren(...streams.map(stream => {
        const card = make("button", "card");
        card.append(picture(stream.picture, "wide"), make("strong", "", stream.name), make("span", "title", stream.title),
            make("span", "small", `${stream.game || "No category"} · ${number(stream.viewers)} watching`));
        card.onclick = () => find(stream.login);
        return card;
    }));
    $("updated").textContent = `updated ${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`;
}

async function showChannel(name) {
    const mine = ++asked;
    const channel = await ask(`/api/channel?name=${encodeURIComponent(name)}`);
    if (mine !== asked) return; // a newer search has started
    shown = channel.login;
    const top = make("div", "top");
    const words = make("div");
    const heading = make("h2");
    heading.append(link(`https://www.twitch.tv/${channel.login}`, channel.name), make("span", channel.stream ? "badge live" : "badge", channel.stream ? "LIVE" : "Offline"));
    words.append(heading, make("p", "small", channel.about));
    top.append(picture(channel.picture, "face"), words);
    const box = $("channel");
    box.replaceChildren(top);
    if (channel.stream) {
        const now = make("dl");
        for (const [label, value] of [["Watching", number(channel.stream.viewers)], ["Live for", since(channel.stream.started)],
            ["Category", channel.stream.game || "None"], ["Title", channel.stream.title]]) {
            const pair = make("div");
            pair.append(make("dt", "", label), make("dd", "", value));
            now.append(pair);
        }
        box.append(now);
    }
    box.append(make("h3", "", channel.clips.length ? "Most watched clips" : "No clips yet"));
    const clips = make("div", "cards");
    clips.append(...channel.clips.map(clip => {
        const card = make("div", "card");
        card.append(picture(clip.picture, "wide"), link(clip.link, clip.title), make("span", "small", `${number(clip.views)} views · ${clip.seconds} s`));
        return card;
    }));
    box.append(clips);
    box.hidden = false;
}

// Shows the first problem of the jobs, unless something newer has been started since
async function run(...jobs) {
    const mine = ++jobsStarted;
    const results = await Promise.allSettled(jobs);
    if (mine !== jobsStarted) return;
    const failed = results.find(result => result.status === "rejected");
    $("problem").textContent = failed ? failed.reason.message : "";
}

function find(name) {
    $("name").value = name;
    searching++;
    run(showChannel(name)).finally(() => searching--).then(() => window.scrollTo({ top: 0, behavior: "smooth" }));
}

$("search").onsubmit = event => {
    event.preventDefault();
    find($("name").value);
};

run(showLive());
function refresh() {
    if (!document.hidden && !searching) run(showLive(), ...(shown ? [showChannel(shown)] : [])); // never in the way of a search
}
setInterval(refresh, REFRESH);
