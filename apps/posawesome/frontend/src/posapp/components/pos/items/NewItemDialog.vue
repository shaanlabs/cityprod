<template>
	<v-dialog
		:model-value="modelValue"
		@update:model-value="$emit('update:modelValue', $event)"
		max-width="500px"
	>
		<v-card>
			<v-card-title class="text-h6 pa-4">
				{{ __("Create New Item") }}
			</v-card-title>
			<v-card-text class="pa-4">
				<div> 
					<v-row dense>
						<v-col cols="12">
							<v-text-field
								v-model="form.item_name"
								data-test="new-item-name"
								:label="frappe._('Item Name')"
								density="compact"
								variant="outlined"
								class="pos-themed-input"
								:rules="[(v) => !!v || __('* Required')]"
							></v-text-field>
						</v-col>
						<v-col cols="12">
							<div class="d-flex flex-wrap align-center ga-2">
								<v-text-field
									v-model="form.barcode"
									data-test="new-item-barcode"
									:label="frappe._('Barcode')"
									density="compact"
									variant="outlined"
									class="pos-themed-input flex-grow-1"
								></v-text-field>
								<v-btn
									v-if="cameraEnabled"
									data-test="new-item-camera-scan"
									color="secondary"
									variant="tonal"
									class="mb-4"
									@click="emit('request-camera-scan')"
								>
									{{ __("Scan with Camera") }}
								</v-btn>
							</div>
						</v-col>
						<v-col cols="12">
							<v-select
								v-model="form.item_group"
								data-test="new-item-group"
								:items="itemsGroup.filter((g) => g !== 'ALL')"
								:label="frappe._('Item Group')"
								density="compact"
								variant="outlined"
								class="pos-themed-input"
								:rules="[(v) => !!v || __('* Required')]"
							></v-select>
						</v-col>
						<v-col cols="12">
							<v-autocomplete
								v-model="form.stock_uom"
								data-test="new-item-stock-uom"
								:items="uomList"
								:label="frappe._('Stock UOM')"
								density="compact"
								variant="outlined"
								class="pos-themed-input"
								:rules="[(v) => !!v || __('* Required')]"
							></v-autocomplete>
						</v-col>
						<v-col cols="12" class="mt-3">
							<v-checkbox
								v-model="form.gst_applicable"
								data-test="new-item-gst-applicable"
								:label="frappe._('GST Applicable')"
								density="compact"
								color="primary"
								hide-details
							></v-checkbox>
						</v-col>
					</v-row>
				</div>
			</v-card-text>
			<v-card-actions class="pa-4 pt-0">
				<v-spacer></v-spacer>
				<v-btn color="error" variant="text" @click="close">
					{{ __("Cancel") }}
				</v-btn>
				<v-btn
					data-test="new-item-submit"
					color="primary"
					variant="tonal"
					@click="submit"
					:loading="loading"
				>
					{{ __("Create") }}
				</v-btn>
			</v-card-actions>
		</v-card>
	</v-dialog>
</template>

<script setup>
import { ref, reactive, watch, onMounted } from "vue";
import itemService from "../../../services/itemService";

const props = defineProps({
	modelValue: { type: Boolean, default: false },
	itemsGroup: { type: Array, default: () => [] },
	cameraEnabled: { type: Boolean, default: false },
	scannedBarcode: { type: String, default: "" },
});

const emit = defineEmits(["update:modelValue", "item-created", "request-camera-scan"]);

const loading = ref(false);
const uomList = ref([]);

const form = reactive({
	item_name: "",
	barcode: "",
	item_group: "",
	stock_uom: "Nos",
	gst_applicable: false,
});

const resetForm = () => {
	form.item_name = "";
	form.barcode = (props.scannedBarcode || "").trim();
	form.item_group =
		props.itemsGroup.length > 1 && props.itemsGroup[1] !== "ALL"
			? props.itemsGroup[1]
			: props.itemsGroup[0] !== "ALL"
				? props.itemsGroup[0]
				: "";
	form.stock_uom = "Nos";
	form.gst_applicable = false;
};

watch(() => props.modelValue, (val) => { if (val) resetForm(); });
watch(() => props.scannedBarcode, (barcode) => {
	const b = (barcode || "").trim();
	if (b) form.barcode = b;
});

const getUOMs = async () => {
	if (uomList.value.length) return;
	try {
		const r = await itemService.getUOMs();
		if (r) uomList.value = r.map((d) => d.name);
	} catch (e) {
		uomList.value = ["Nos", "Kg", "Meter", "Box"];
	}
};


const close = () => emit("update:modelValue", false);

const submit = async () => {
	if (!form.item_name || !form.item_name.trim()) {
		frappe.msgprint(__("Item Name is required"));
		return;
	}
	if (!form.item_group) {
		frappe.msgprint(__("Item Group is required"));
		return;
	}
	if (!form.stock_uom) {
		frappe.msgprint(__("Stock UOM is required"));
		return;
	}

	loading.value = true;
	try {
		// Let Frappe auto-generate the item_code via naming series
		const res = await itemService.createItem({
			item_name: form.item_name,
			barcode: form.barcode,
			item_group: form.item_group,
			stock_uom: form.stock_uom,
			gst_applicable: form.gst_applicable ? 1 : 0,
		});

		const newItem = res.message || res;
		newItem.actual_qty = 0;

		// Save buying and selling prices using the auto-generated item_code

		frappe.show_alert({
			message: __("Item created successfully"),
			indicator: "green",
		});

		emit("item-created", newItem);
		close();
	} catch (e) {
		console.error(e);
		frappe.msgprint(__("Failed to create item."));
	} finally {
		loading.value = false;
	}
};

onMounted(() => {
	getUOMs();
});
</script>