package com.crazymotives.junction;

import com.crazymotives.CrazymotivesMod;
import com.mojang.serialization.Codec;
import net.fabricmc.fabric.api.attachment.v1.AttachmentRegistry;
import net.fabricmc.fabric.api.attachment.v1.AttachmentType;
import net.minecraft.core.component.DataComponents;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.world.entity.vehicle.minecart.AbstractMinecart;
import net.minecraft.world.item.ItemStack;
import org.jspecify.annotations.Nullable;

/**
 * The optional "destination" string a minecart can carry.
 *
 * <p>Stored with the Fabric data-attachment API, so it survives saving/loading
 * without a mixin on the entity class.
 */
public final class CartDestination {

	public static final AttachmentType<String> DESTINATION = AttachmentRegistry.createPersistent(
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "destination"),
			Codec.STRING);

	private CartDestination() {
	}

	public static @Nullable String get(AbstractMinecart cart) {
		return cart.getAttached(DESTINATION);
	}

	public static void set(AbstractMinecart cart, String destination) {
		cart.setAttached(DESTINATION, destination);
	}

	public static void clear(AbstractMinecart cart) {
		cart.removeAttached(DESTINATION);
	}

	/** The destination encoded in a Destination Tag = its (anvil) custom name. */
	public static @Nullable String nameOf(ItemStack stack) {
		Component name = stack.get(DataComponents.CUSTOM_NAME);
		if (name == null) {
			return null;
		}
		String s = name.getString().trim();
		return s.isEmpty() ? null : s;
	}
}
