<template>
  <div class="flex flex-col gap-2 rounded-lg border bg-white p-4">
    <div class="flex items-start justify-between gap-2">
      <div>
        <div class="font-medium text-gray-900">
          {{ row.document_type }}
          <span v-if="row.mandatory" class="text-red-600">*</span>
        </div>
        <div v-if="rules?.instructions" class="mt-1 text-sm text-gray-600">
          {{ rules.instructions }}
        </div>
        <div v-if="rules" class="mt-1 text-xs text-gray-500">
          {{ rules.file_types.join(', ') }} · up to {{ rules.max_size_mb }} MB
        </div>
      </div>
      <Badge
        :label="row.status"
        :theme="DOCUMENT_THEMES[row.status] || 'gray'"
      />
    </div>

    <div
      v-if="row.status === 'Rejected' && row.remarks"
      class="rounded bg-red-50 p-2 text-sm text-red-700"
    >
      {{ row.remarks }}
    </div>

    <a
      v-if="row.file"
      :href="row.file"
      target="_blank"
      class="text-sm text-gray-700 underline"
    >
      {{ row.file_name }}
    </a>

    <FileUploader
      v-if="editable"
      :fileTypes="rules?.file_types"
      :validateFile="checkSize"
      doctype="Student Applicant"
      :docname="applicationName"
      :fieldname="row.name"
      :uploadEndpoint="UPLOAD_ENDPOINT"
      @success="emit('uploaded')"
    >
      <template #default="{ uploading, progress, error, openFileSelector }">
        <div class="flex items-center gap-3">
          <Button
            :label="row.file ? 'Replace File' : 'Upload File'"
            :loading="uploading"
            @click="openFileSelector"
          />
          <span v-if="uploading" class="text-sm text-gray-600">
            {{ progress }}%
          </span>
        </div>
        <ErrorMessage class="mt-2" :message="error" />
      </template>
    </FileUploader>
  </div>
</template>

<script setup>
import { Badge, Button, ErrorMessage, FileUploader } from 'frappe-ui'
import { ADMISSIONS_API, DOCUMENT_THEMES } from '@/utils/apply'

const UPLOAD_ENDPOINT = `/api/method/${ADMISSIONS_API}.upload_document`

const props = defineProps({
  applicationName: { type: String, required: true },
  row: { type: Object, required: true },
  rules: { type: Object, default: null },
  editable: { type: Boolean, default: false },
})
const emit = defineEmits(['uploaded'])

function checkSize(file) {
  const maxSize = (props.rules?.max_size_mb || 5) * 1024 * 1024
  if (file.size > maxSize) {
    return `The file is larger than ${props.rules?.max_size_mb || 5} MB.`
  }
}
</script>
