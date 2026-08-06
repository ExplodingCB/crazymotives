package com.crazymotives.cart;

import com.crazymotives.CrazymotivesMod;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.MobCategory;

public final class ModCarts {
	public static final ResourceKey<EntityType<?>> WOODEN_MINECART_KEY = ResourceKey.create(
			Registries.ENTITY_TYPE,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "wooden_minecart"));

	public static final ResourceKey<EntityType<?>> DIAMOND_MINECART_KEY = ResourceKey.create(
			Registries.ENTITY_TYPE,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "diamond_minecart"));

	public static final ResourceKey<EntityType<?>> NETHERITE_MINECART_KEY = ResourceKey.create(
			Registries.ENTITY_TYPE,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "netherite_minecart"));

	public static final EntityType<TieredMinecartEntity> WOODEN_MINECART = Registry.register(
			BuiltInRegistries.ENTITY_TYPE,
			WOODEN_MINECART_KEY,
			EntityType.Builder.of(TieredMinecartEntity::new, MobCategory.MISC)
					.noLootTable()
					.sized(0.98f, 0.7f)
					.passengerAttachments(0.1875f)
					.clientTrackingRange(8)
					.build(WOODEN_MINECART_KEY));

	public static final EntityType<TieredMinecartEntity> DIAMOND_MINECART = Registry.register(
			BuiltInRegistries.ENTITY_TYPE,
			DIAMOND_MINECART_KEY,
			EntityType.Builder.of(TieredMinecartEntity::new, MobCategory.MISC)
					.noLootTable()
					.sized(0.98f, 0.7f)
					.passengerAttachments(0.1875f)
					.clientTrackingRange(8)
					.build(DIAMOND_MINECART_KEY));

	public static final EntityType<TieredMinecartEntity> NETHERITE_MINECART = Registry.register(
			BuiltInRegistries.ENTITY_TYPE,
			NETHERITE_MINECART_KEY,
			EntityType.Builder.of(TieredMinecartEntity::new, MobCategory.MISC)
					.noLootTable()
					.sized(0.98f, 0.7f)
					.passengerAttachments(0.1875f)
					.clientTrackingRange(8)
					.build(NETHERITE_MINECART_KEY));

	private ModCarts() {
	}

	public static void register() {
	}
}
