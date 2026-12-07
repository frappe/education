<template>
  <div class="flex flex-col gap-4">
    <div class="flex items-start justify-between gap-2">
      <div>
        <h1 class="text-xl font-semibold text-gray-900">
          {{ application.register_title }}
        </h1>
        <p class="mt-1 text-sm text-gray-600">
          Application {{ application.name }}
          <span v-if="application.course"> · {{ application.course }}</span>
        </p>
      </div>
      <Badge
        size="lg"
        :label="application.application_status"
        :theme="STATUS_THEMES[application.application_status] || 'gray'"
      />
    </div>

    <div
      v-if="application.status_reason"
      class="rounded-lg border bg-white p-4 text-sm text-gray-700"
    >
      {{ application.status_reason }}
    </div>

    <section
      v-if="hasOffer"
      class="flex flex-col gap-3 rounded-lg border bg-white p-4"
    >
      <h2 class="text-base font-semibold text-gray-900">Offer</h2>
      <p v-if="application.application_status === 'Offered'" class="text-sm">
        You have an offer of admission. Please answer by
        <b>{{ formatDate(application.offer_expiry_date) }}</b
        >.
      </p>
      <p v-else class="text-sm">
        You accepted the offer.
        <a
          v-if="application.application_status === 'Admitted'"
          href="/student-portal/schedule"
          class="underline"
          >Go to the student portal</a
        >
      </p>
      <div class="flex flex-wrap gap-2">
        <Button
          icon-left="lucide-download"
          label="Offer Letter"
          :href="offerLetterUrl"
        />
        <template v-if="application.application_status === 'Offered'">
          <Button
            variant="solid"
            label="Accept Offer"
            @click="confirm('accept')"
          />
          <Button label="Decline Offer" @click="confirm('decline')" />
        </template>
      </div>
    </section>

    <section class="rounded-lg border bg-white p-4">
      <h2 class="mb-3 text-base font-semibold text-gray-900">Progress</h2>
      <StatusTimeline :application="application" />
    </section>

    <section
      v-if="application.interviews.length"
      class="flex flex-col gap-2 rounded-lg border bg-white p-4"
    >
      <h2 class="text-base font-semibold text-gray-900">
        Interviews and tests
      </h2>
      <div
        v-for="interview in application.interviews"
        :key="interview.scheduled_on"
        class="text-sm text-gray-700"
      >
        <b>{{ interview.interview_type }}</b> ·
        {{ formatDateTime(interview.scheduled_on) }} ·
        {{ interview.duration }} minutes
        <span v-if="interview.room"> · {{ interview.room }}</span>
        <span v-if="interview.status !== 'Scheduled'">
          · {{ interview.status }}</span
        >
      </div>
    </section>

    <section v-if="application.documents.length" class="flex flex-col gap-3">
      <h2 class="text-base font-semibold text-gray-900">Documents</h2>
      <DocumentUpload
        v-for="row in application.documents"
        :key="row.name"
        :applicationName="application.name"
        :row="row"
        :rules="rulesFor(row)"
        :editable="row.status === 'Rejected'"
        @uploaded="emit('reload')"
      />
    </section>

    <ErrorMessage :message="respond.error || withdraw.error" />

    <div v-if="canWithdraw">
      <Button
        theme="red"
        variant="ghost"
        label="Withdraw Application"
        @click="confirm('withdraw')"
      />
    </div>

    <Dialog
      v-model:open="dialog.open"
      :title="dialog.title"
      :message="dialog.message"
      :actions="dialog.actions"
    />
  </div>
</template>

<script setup>
import { computed, reactive } from 'vue'
import { Badge, Button, Dialog, ErrorMessage, createResource } from 'frappe-ui'
import DocumentUpload from '@/components/apply/DocumentUpload.vue'
import StatusTimeline from '@/components/apply/StatusTimeline.vue'
import {
  ADMISSIONS_API,
  FINAL_STATUSES,
  STATUS_THEMES,
  formatDate,
  formatDateTime,
} from '@/utils/apply'

const props = defineProps({
  application: { type: Object, required: true },
})
const emit = defineEmits(['update', 'reload'])

const OFFER_STATUSES = ['Offered', 'Approved', 'Admitted']

const hasOffer = computed(() =>
  OFFER_STATUSES.includes(props.application.application_status)
)
const canWithdraw = computed(
  () => !FINAL_STATUSES.includes(props.application.application_status)
)
const offerLetterUrl = computed(
  () =>
    `/api/method/${ADMISSIONS_API}.download_offer_letter?name=${encodeURIComponent(
      props.application.name
    )}`
)

const respond = createResource({
  url: `${ADMISSIONS_API}.respond_to_offer`,
  onSuccess: (data) => emit('update', data),
})
const withdraw = createResource({
  url: `${ADMISSIONS_API}.withdraw_application`,
  onSuccess: (data) => emit('update', data),
})

const CONFIRMATIONS = {
  accept: {
    title: 'Accept the offer?',
    message: 'We will create your student record.',
    label: 'Accept Offer',
    run: () => respond.submit({ name: props.application.name, accept: true }),
  },
  decline: {
    title: 'Decline the offer?',
    message: 'You cannot accept the offer after you decline it.',
    label: 'Decline Offer',
    theme: 'red',
    run: () => respond.submit({ name: props.application.name, accept: false }),
  },
  withdraw: {
    title: 'Withdraw your application?',
    message: 'You cannot apply to this intake again after you withdraw.',
    label: 'Withdraw',
    theme: 'red',
    run: () => withdraw.submit({ name: props.application.name }),
  },
}

const dialog = reactive({ open: false, title: '', message: '', actions: [] })

function confirm(kind) {
  const config = CONFIRMATIONS[kind]
  Object.assign(dialog, {
    open: true,
    title: config.title,
    message: config.message,
    actions: [
      {
        label: config.label,
        variant: 'solid',
        theme: config.theme || 'gray',
        onClick: async ({ close }) => {
          await config.run()
          close()
        },
      },
    ],
  })
}

function rulesFor(row) {
  return (props.application.form?.documents || []).find(
    (rules) => rules.document_type === row.document_type
  )
}
</script>
