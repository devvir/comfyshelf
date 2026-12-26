// Built from page/ (npm run extensions in web/). Change that, not this.
import { Client } from "./shared-D77wXXiP.js";
// ../extensions/editor/web/src/start.ts
/** A new project with these media placed one after another; resolves to its id. */
async function startProject(host, sources, name = "Untitled") {
	return (await new Client(host).create({
		name,
		sources
	})).project.id;
}
export { startProject };
