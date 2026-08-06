package com.crazymotives.guide;

import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;

/**
 * The Crazymotives Rail Manual.
 *
 * <p>The item carries a {@code minecraft:written_book_content} default
 * component, so it is a real, readable book with its own cover texture:
 * {@code ServerPlayer#openItemGui} only checks for that component, and the
 * client builds its {@code BookViewScreen} straight off it as well. No mixin,
 * no custom screen, no client-side code at all.
 */
public class GuideBookItem extends Item {

	public GuideBookItem(Properties properties) {
		super(properties);
	}

	@Override
	public InteractionResult use(Level level, Player player, InteractionHand hand) {
		ItemStack stack = player.getItemInHand(hand);
		if (player instanceof ServerPlayer serverPlayer) {
			serverPlayer.openItemGui(stack, hand);
		}
		return InteractionResult.SUCCESS;
	}
}
