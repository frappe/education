<template>
  <LoadingText v-if="application.loading && !application.data" />
  <ErrorMessage v-else-if="application.error" :message="application.error" />
  <template v-else-if="application.data">
    <ApplicationForm
      v-if="application.data.can_edit"
      :application="application.data"
      @update="application.setData($event)"
      @reload="application.reload()"
    />
    <ApplicationStatus
      v-else
      :application="application.data"
      @update="application.setData($event)"
      @reload="application.reload()"
    />
  </template>
</template>

<script setup>
import { ErrorMessage, LoadingText, createResource } from 'frappe-ui'
import ApplicationForm from '@/components/apply/ApplicationForm.vue'
import ApplicationStatus from '@/components/apply/ApplicationStatus.vue'
import { ADMISSIONS_API } from '@/utils/apply'

const props = defineProps({
  name: { type: String, required: true },
})

const application = createResource({
  url: `${ADMISSIONS_API}.get_application`,
  method: 'GET',
  params: { name: props.name },
  auto: true,
})
</script>
