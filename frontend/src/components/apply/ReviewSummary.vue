<template>
  <div class="flex flex-col gap-4 text-sm">
    <p class="text-gray-700">
      Check your answers. You cannot change them after you submit.
    </p>

    <dl
      v-for="(group, key) in fields"
      :key="key"
      class="grid grid-cols-1 gap-x-4 gap-y-2 sm:grid-cols-2"
    >
      <div v-for="field in group" :key="field.name">
        <dt class="text-gray-500">{{ field.label }}</dt>
        <dd class="text-gray-900">{{ values[field.name] || '-' }}</dd>
      </div>
    </dl>

    <dl
      v-if="application.form?.questions?.length"
      class="grid grid-cols-1 gap-y-2"
    >
      <div
        v-for="question in application.form.questions"
        :key="question.fieldname"
      >
        <dt class="text-gray-500">{{ question.label }}</dt>
        <dd class="text-gray-900">
          {{ formatAnswer(question, answers[question.fieldname]) }}
        </dd>
      </div>
    </dl>

    <ul v-if="application.documents.length" class="flex flex-col gap-1">
      <li
        v-for="row in application.documents"
        :key="row.name"
        class="flex justify-between"
      >
        <span class="text-gray-700">{{ row.document_type }}</span>
        <span :class="row.file ? 'text-gray-900' : 'text-red-600'">
          {{ row.file ? row.file_name : row.mandatory ? 'Missing' : '-' }}
        </span>
      </li>
    </ul>
  </div>
</template>

<script setup>
defineProps({
  application: { type: Object, required: true },
  values: { type: Object, required: true },
  answers: { type: Object, required: true },
  fields: { type: Object, required: true },
})

function formatAnswer(question, value) {
  if (question.fieldtype === 'Check') return value === '1' ? 'Yes' : 'No'
  return value || '-'
}
</script>
