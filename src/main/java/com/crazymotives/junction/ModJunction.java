package com.crazymotives.junction;

import java.util.Set;

import com.crazymotives.CrazymotivesMod;
import net.fabricmc.fabric.api.event.player.UseEntityCallback;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.vehicle.minecart.AbstractMinecart;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.block.state.BlockBehaviour;

/** Registration for the junction rail, its block entity and the Destination Tag item. */
public final class ModJunction {

	public static final ResourceKey<Block> JUNCTION_RAIL_BLOCK_KEY = ResourceKey.create(
			Registries.BLOCK,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "junction_rail"));

	public static final Block JUNCTION_RAIL = Registry.register(
			BuiltInRegistries.BLOCK,
			JUNCTION_RAIL_BLOCK_KEY,
			new JunctionRailBlock(BlockBehaviour.Properties.ofFullCopy(Blocks.RAIL)
					.setId(JUNCTION_RAIL_BLOCK_KEY)));

	public static final ResourceKey<Item> JUNCTION_RAIL_ITEM_KEY = ResourceKey.create(
			Registries.ITEM,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "junction_rail"));

	public static final Item JUNCTION_RAIL_ITEM = Registry.register(
			BuiltInRegistries.ITEM,
			JUNCTION_RAIL_ITEM_KEY,
			new BlockItem(JUNCTION_RAIL, new Item.Properties().setId(JUNCTION_RAIL_ITEM_KEY)));

	public static final BlockEntityType<JunctionRailBlockEntity> JUNCTION_RAIL_BLOCK_ENTITY = Registry.register(
			BuiltInRegistries.BLOCK_ENTITY_TYPE,
			ResourceKey.create(Registries.BLOCK_ENTITY_TYPE,
					Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "junction_rail")),
			new BlockEntityType<>(JunctionRailBlockEntity::new, Set.of(JUNCTION_RAIL)));

	public static final ResourceKey<Item> DESTINATION_TAG_KEY = ResourceKey.create(
			Registries.ITEM,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "destination_tag"));

	public static final Item DESTINATION_TAG = Registry.register(
			BuiltInRegistries.ITEM,
			DESTINATION_TAG_KEY,
			new Item(new Item.Properties().stacksTo(16).setId(DESTINATION_TAG_KEY)));

	private ModJunction() {
	}

	/** Forces the static initializers to run and hooks up the tag-a-cart interaction. */
	public static void register() {
		// Right-clicking a minecart with a named Destination Tag stores that name
		// on the cart; sneak-right-clicking with an unnamed tag clears it.
		UseEntityCallback.EVENT.register((player, level, hand, entity, hitResult) -> {
			ItemStack stack = player.getItemInHand(hand);
			if (!stack.is(DESTINATION_TAG) || !(entity instanceof AbstractMinecart cart)) {
				return InteractionResult.PASS;
			}
			if (level.isClientSide()) {
				return InteractionResult.SUCCESS;
			}
			String destination = CartDestination.nameOf(stack);
			if (destination == null) {
				CartDestination.clear(cart);
				player.sendSystemMessage(Component.literal(
						"Destination cleared (name the tag in an anvil to set one)."));
			} else {
				CartDestination.set(cart, destination);
				player.sendSystemMessage(Component.literal(
						"Minecart destination set to \"" + destination + "\"."));
			}
			return InteractionResult.SUCCESS_SERVER;
		});
	}
}
