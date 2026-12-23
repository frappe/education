import { createRouter, createWebHistory } from 'vue-router'
import { createResource } from 'frappe-ui'
import { ADMISSIONS_API } from '@/utils/apply'
import { usersStore } from '@/stores/user'
import { sessionStore } from '@/stores/session'
import { studentStore } from '@/stores/student'

const routes = [
  { path: '/', redirect: '/fees' },
  { path: '/student-portal', redirect: '/fees' },
  {
    path: '/schedule',
    name: 'Schedule',
    component: () => import('@/pages/Schedule.vue'),
  },
  {
    path: '/grades',
    name: 'Grades',
    component: () => import('@/pages/Grades.vue'),
  },
  {
    path: '/fees',
    name: 'Fees',
    component: () => import('@/pages/Fees.vue'),
  },
  {
    path: '/attendance',
    name: 'Attendance',
    component: () => import('@/pages/Attendance.vue'),
  },
  // Admissions: open to guests and to applicants who are not students yet
  {
    path: '/apply',
    name: 'Apply',
    component: () => import('@/pages/apply/Registers.vue'),
    meta: { public: true, layout: 'apply' },
  },
  {
    path: '/apply/my',
    name: 'MyApplications',
    component: () => import('@/pages/apply/MyApplications.vue'),
    meta: { applicant: true, layout: 'apply' },
  },
  {
    path: '/apply/application/:name',
    name: 'Application',
    component: () => import('@/pages/apply/Application.vue'),
    props: true,
    meta: { applicant: true, layout: 'apply' },
  },
  {
    path: '/apply/:register',
    name: 'ApplyStart',
    component: () => import('@/pages/apply/Start.vue'),
    props: true,
    meta: { public: true, layout: 'apply' },
  },
  {
    path: '/:catchAll(.*)',
    redirect: '/schedule',
  },
]

let router = createRouter({
  history: createWebHistory('/student-portal'),
  routes,
})

router.beforeEach(async (to, from) => {
  if (to.meta.public) return true

  const { isLoggedIn } = sessionStore()
  if (!isLoggedIn) {
    const redirectTo = encodeURIComponent(`/student-portal${to.fullPath}`)
    window.location.href = `/login?redirect-to=${redirectTo}`
    return false
  }

  if (to.meta.applicant) return true

  const { user } = usersStore()
  const { student } = studentStore()

  if (user.data.length === 0) {
    await user.reload()
  }
  const info = await student.reload()
  // a failed lookup resolves too; only "no Student" means admissions
  if (!info && !student.error) return getNonStudentRoute()
})

// Not a student yet: applicants go to their applications, or to the open
// intakes when they have none. Desk users go to the desk.
async function getNonStudentRoute() {
  if (document.cookie.includes('system_user=yes')) {
    window.location.href = '/app'
    return false
  }
  const applications = await createResource({
    url: `${ADMISSIONS_API}.get_my_applications`,
    method: 'GET',
  }).fetch()
  return { name: applications?.length ? 'MyApplications' : 'Apply' }
}

export default router
