import { createRouter, createWebHashHistory } from "vue-router";
import PortalView from "../views/PortalView.vue";
import OverviewView from "../views/OverviewView.vue";
import DatasourcesView from "../views/DatasourcesView.vue";
import SubjectsView from "../views/SubjectsView.vue";
import DatasetsView from "../views/DatasetsView.vue";
import BoardsView from "../views/BoardsView.vue";
import McpView from "../views/McpView.vue";

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: "/", redirect: "/portal" },
    { path: "/portal", name: "portal", component: PortalView },
    { path: "/portal/:subject/:board", name: "portal-board", component: PortalView },
    { path: "/console/overview", name: "overview", component: OverviewView },
    { path: "/console/datasources", name: "datasources", component: DatasourcesView },
    { path: "/console/subjects", name: "subjects", component: SubjectsView },
    { path: "/console/datasets", name: "datasets", component: DatasetsView },
    { path: "/console/boards", name: "boards", component: BoardsView },
    { path: "/console/mcp", name: "mcp", component: McpView },
  ],
});

export default router;
