import { createRouter, createWebHashHistory } from "vue-router";
import PortalView from "../views/PortalView.vue";
import OverviewView from "../views/OverviewView.vue";
import DatasourcesView from "../views/DatasourcesView.vue";
import SubjectsView from "../views/SubjectsView.vue";
import SubjectDetailView from "../views/SubjectDetailView.vue";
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
    { path: "/console/subjects/:code", name: "subject-detail", component: SubjectDetailView },
    { path: "/console/mcp", name: "mcp", component: McpView },
  ],
});

export default router;
