package com.goldenminecart;

import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.MobCategory;

public final class ModEntities {
	public static final ResourceKey<EntityType<?>> GOLDEN_MINECART_KEY = ResourceKey.create(
			Registries.ENTITY_TYPE,
			Identifier.fromNamespaceAndPath(GoldenMinecartMod.MOD_ID, "golden_minecart"));

	public static final EntityType<GoldenMinecart> GOLDEN_MINECART = Registry.register(
			BuiltInRegistries.ENTITY_TYPE,
			GOLDEN_MINECART_KEY,
			EntityType.Builder.of(GoldenMinecart::new, MobCategory.MISC)
					.noLootTable()
					.sized(0.98f, 0.7f)          // same dimensions as a normal minecart
					.passengerAttachments(0.1875f)
					.clientTrackingRange(8)
					.build(GOLDEN_MINECART_KEY));

	private ModEntities() {
	}

	/** Forces the static initializer (and thus the registry call) to run. */
	public static void register() {
	}
}
