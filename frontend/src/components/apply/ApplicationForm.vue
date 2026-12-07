<template>
  <div class="flex flex-col gap-4">
    <div>
      <h1 class="text-xl font-semibold text-gray-900">
        {{ application.register_title }}
      </h1>
      <p class="mt-1 text-sm text-gray-600">
        Application {{ application.name }} · Your answers are saved at every
        step.
      </p>
    </div>

    <StepNav :steps="steps" :current="current" @select="goTo" />

    <div class="flex flex-col gap-4 rounded-lg border bg-white p-4">
      <h2 class="text-base font-semibold text-gray-900">
        {{ steps[current].label }}
      </h2>

      <div
        v-if="fieldsByStep[step.key]"
        class="grid grid-cols-1 gap-4 sm:grid-cols-2"
      >
        <FormControl
          v-for="field in fieldsByStep[step.key]"
          :key="field.name"
          v-model="values[field.name]"
          :type="field.type || 'text'"
          :label="field.label"
          :required="field.required"
          :options="field.options"
        />
      </div>

      <div v-else-if="step.key === 'questions'" class="flex flex-col gap-4">
        <QuestionField
          v-for="question in form.questions"
          :key="question.fieldname"
          v-model="answers[question.fieldname]"
          :question="question"
        />
      </div>

      <div v-else-if="step.key === 'documents'" class="flex flex-col gap-3">
        <DocumentUpload
          v-for="row in application.documents"
          :key="row.name"
          :applicationName="application.name"
          :row="row"
          :rules="rulesFor(row)"
          editable
          @uploaded="emit('reload')"
        />
      </div>

      <ReviewSummary
        v-else-if="step.key === 'review'"
        :application="application"
        :values="values"
        :answers="answers"
        :fields="fieldsByStep"
      />

      <ErrorMessage :message="save.error || submit.error" />

      <div class="flex justify-between">
        <Button
          v-if="current > 0"
          label="Back"
          :disabled="busy"
          @click="goTo(current - 1)"
        />
        <span v-else />
        <Button
          v-if="step.key !== 'review'"
          variant="solid"
          label="Save and Continue"
          :loading="save.loading"
          @click="goTo(current + 1)"
        />
        <Button
          v-else
          variant="solid"
          label="Submit Application"
          :loading="submit.loading"
          @click="submitApplication"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { Button, ErrorMessage, FormControl, createResource } from 'frappe-ui'
import DocumentUpload from '@/components/apply/DocumentUpload.vue'
import QuestionField from '@/components/apply/QuestionField.vue'
import ReviewSummary from '@/components/apply/ReviewSummary.vue'
import StepNav from '@/components/apply/StepNav.vue'
import { getApplicantFields } from '@/components/apply/applicantFields'
import { ADMISSIONS_API } from '@/utils/apply'

const props = defineProps({
  application: { type: Object, required: true },
})
const emit = defineEmits(['update', 'reload'])

const form = computed(() => props.application.form || {})
const fieldsByStep = computed(() => getApplicantFields(props.application))
const values = reactive(pickValues(props.application))
const answers = reactive({ ...props.application.answers })

const steps = computed(() => [
  { key: 'personal', label: 'Personal details' },
  { key: 'address', label: 'Address' },
  ...(form.value.questions?.length
    ? [{ key: 'questions', label: 'Questions' }]
    : []),
  ...(props.application.documents.length
    ? [{ key: 'documents', label: 'Documents' }]
    : []),
  { key: 'review', label: 'Review' },
])
const current = ref(0)
const step = computed(() => steps.value[current.value])

const save = createResource({ url: `${ADMISSIONS_API}.save_application` })
const submit = createResource({
  url: `${ADMISSIONS_API}.submit_application`,
  onSuccess(data) {
    emit('update', data)
  },
})
const busy = computed(() => save.loading || submit.loading)

function pickValues(application) {
  const names = Object.values(getApplicantFields(application))
    .flat()
    .map((field) => field.name)
  return Object.fromEntries(
    names.map((name) => [name, application[name] ?? ''])
  )
}

function rulesFor(row) {
  return (form.value.documents || []).find(
    (rules) => rules.document_type === row.document_type
  )
}

async function persist() {
  await save.submit({
    name: props.application.name,
    data: { ...values, answers: { ...answers } },
  })
}

async function goTo(index) {
  if (index < 0 || index >= steps.value.length) return
  // save when moving forward, so a failed save keeps the applicant on the step
  if (index > current.value) {
    await persist()
    if (save.error) return
  }
  current.value = index
  window.scrollTo({ top: 0 })
}

async function submitApplication() {
  await persist()
  if (save.error) return
  submit.submit({ name: props.application.name })
}
</script>
