<!-- shortcut: copied from frappe-ui/frappe/Billing/TrialBanner.vue; import it from frappe-ui once frappe-ui ships it -->
<template>
  <div
    v-if="!isSidebarCollapsed && showBanner"
    class="flex flex-col gap-3 rounded-lg bg-surface-elevation-2 px-3 py-2.5 text-base shadow-sm"
  >
    <div class="flex flex-col gap-1">
      <div class="inline-flex items-center gap-2 font-medium text-ink-gray-9">
        <Info class="h-4 w-4" />
        {{ trialTitle }}
      </div>
      <div class="text-p-sm text-ink-gray-7">
        Upgrade to a paid plan for uninterrupted services
      </div>
    </div>
    <Button
      label="Upgrade plan"
      theme="blue"
      variant="solid"
      @click="upgradePlan"
    >
      <template #prefix>
        <Zap class="h-4 w-4" />
      </template>
    </Button>
  </div>
  <Button v-else-if="isSidebarCollapsed && showBanner" @click="upgradePlan">
    <Zap class="my-0.5 h-4 shrink-0" />
  </Button>
</template>
<script setup>
import { Button, createResource } from 'frappe-ui'
import { Info, Zap } from 'lucide-vue-next'
import { computed, ref } from 'vue'

defineProps({
  isSidebarCollapsed: {
    type: Boolean,
    default: false,
  },
})

const trialEndDays = ref(0)
const showBanner = ref(false)
const baseEndpoint = ref('https://frappecloud.com')
const siteName = ref('')

const trialTitle = computed(() =>
  trialEndDays.value > 1
    ? `Trial ends in ${trialEndDays.value} days`
    : 'Trial ends tomorrow'
)

createResource({
  url: 'frappe.integrations.frappe_providers.frappecloud_billing.current_site_info',
  cache: 'current_site_info_data',
  auto: true,
  onSuccess: (data) => {
    trialEndDays.value = calculateTrialEndDays(data.trial_end_date)
    baseEndpoint.value = data.base_url
    siteName.value = data.site_name
    showBanner.value = data.plan.is_trial_plan && trialEndDays.value > 0
  },
})

function calculateTrialEndDays(trialEndDate) {
  if (!trialEndDate) return 0
  const diffTime = new Date(trialEndDate) - new Date()
  return Math.ceil(diffTime / (1000 * 60 * 60 * 24))
}

function upgradePlan() {
  window.open(
    `${baseEndpoint.value}/dashboard/sites/${siteName.value}`,
    '_blank'
  )
}
</script>
